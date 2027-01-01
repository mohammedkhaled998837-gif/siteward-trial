"""Every screen action can be undone or corrected from the screen."""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E001,Omar Hassan,Carpenter,Riverside Tower,2024-01-08,employee\n"
    "E002,Jane Smith,Welder,Riverside Tower,2024-02-01,employee\n"
)
HOURS = (
    "employee_id,site,period_start,period_end,hours_worked\n"
    "E001,Riverside Tower,2026-01-01,2026-01-31,160\n"
    "E002,Riverside Tower,2026-01-01,2026-01-31,160\n"
)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"


class UndoCorrectTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def import_file(self, kind, text):
        return self.c.post(
            f"/import/{kind}",
            {"encoding": "utf-8"},
            files={"file": (f"{kind}.csv", text.encode())},
        )

    def test_import_batch_reversed_and_reapplied(self):
        self.import_file("roster", ROSTER)
        _s, _h, body = self.import_file("hours", HOURS)
        self.assertIn("Batch #2", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(2,)])
        self.c.post("/import/batch/2/reverse")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])
        # Same file may be applied again after reversal.
        _s, _h, body = self.import_file("hours", HOURS)
        self.assertIn("Hours imported: 2", body)
        # Reverse roster batch: added workers removed. The reapplied
        # hours batch is reversed first — reversing the roster batch
        # while its workers still have hours rows is refused by name
        # so the hours are never orphaned (see
        # test_batch_reverse2075); the old sequence asserted the
        # orphaning itself.
        self.c.post("/import/batch/3/reverse")
        self.c.post("/import/batch/1/reverse")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(0,)])
        _s, _h, body = self.c.request("GET", "/corrections")
        self.assertIn("reversed", body)

    def test_incident_edit_withdraw_restore(self):
        self.import_file("roster", ROSTER)
        status, _headers, _b = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "E001",
                "site_id": "1",
                "incident_date": "2026-02-03",
                "location": "Level 3",
                "description": "Sprained ankle",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "5",
                "restricted": "1",
                "restriction_days": "3",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT recordable, case_number FROM incidents"), [(1, "2026-01")]
        )
        self.c.post("/incidents/1/withdraw", {"reason": "entered twice"})
        _s, _h, body = self.c.request("GET", "/forms/300?site=1&year=2026")
        self.assertNotIn("Omar Hassan", body)
        self.c.post("/incidents/1/restore")
        _s, _h, body = self.c.request("GET", "/forms/300?site=1&year=2026")
        self.assertIn("Omar Hassan", body)
        # Edit facts: first aid only now -> not recordable.
        self.c.post(
            "/incidents/1/edit",
            {
                "worker_employee_id": "E001",
                "site_id": "1",
                "incident_date": "2026-02-03",
                "location": "Level 3",
                "description": "Sprained ankle, bandaged",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
            },
        )
        self.assertEqual(self.sql("SELECT recordable FROM incidents"), [(0,)])

    def test_inspection_observation_photo_correct_and_withdraw(self):
        _status, _headers, _b = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara",
                "area": "Steel",
                "status": "done",
            },
        )
        self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Missing guardrail",
                "location": "Level 2",
                "severity": "high",
                "observer": "Sara",
                "observed_date": "2026-02-01",
            },
            files={"photo": ("edge.jpg", JPEG)},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(1,)])
        self.c.post(
            "/observations/1/edit",
            {
                "description": "Missing guardrail at stair core",
                "location": "Level 2",
                "severity": "high",
                "observer": "Sara",
                "observed_date": "2026-02-01",
            },
        )
        self.assertEqual(
            self.sql("SELECT description FROM observations"),
            [("Missing guardrail at stair core",)],
        )
        self.c.post("/observations/1/close", {"closure_note": "Guardrail installed"})
        self.c.post("/observations/1/reopen", {"reason": "guard removed"})
        self.assertEqual(self.sql("SELECT status FROM observations"), [("open",)])
        self.c.post("/photos/1/delete")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(0,)])
        self.c.post("/observations/1/withdraw", {"reason": "duplicate"})
        self.c.post("/observations/1/restore", {"reason": "sheet confirmed"})
        self.assertEqual(self.sql("SELECT withdrawn FROM observations"), [(0,)])
        self.c.post(
            "/inspections/1/edit",
            {
                "site_id": "1",
                "inspection_date": "2026-02-02",
                "inspector": "Sara Nasser",
                "area": "Steel",
                "status": "done",
            },
        )
        self.assertEqual(
            self.sql("SELECT inspector FROM inspections"), [("Sara Nasser",)]
        )
        self.c.post("/inspections/1/withdraw", {"reason": "wrong site"})
        self.c.post("/inspections/1/restore", {"reason": "round confirmed"})
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(0,)])

    def test_action_close_reopen_reassign_withdraw(self):
        self.c.post(
            "/actions/new",
            {
                "title": "Install guardrail",
                "site_id": "1",
                "owner": "Omar",
                "due_date": "2026-02-10",
            },
        )
        self.c.post("/actions/1/close", {})  # no route; close is on detail
        self.c.post(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Photo of guardrail",
                "verified_by": "Sara",
            },
            files={"evidence": ("guard.jpg", JPEG)},
        )
        self.assertEqual(self.sql("SELECT status FROM actions"), [("closed",)])
        self.c.post("/actions/1", {"form": "reopen", "reason": "guardrail loose"})
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])
        self.c.post(
            "/actions/1/edit",
            {
                "title": "Install guardrail",
                "site_id": "1",
                "owner": "Jane",
                "due_date": "2026-02-12",
            },
        )
        self.assertEqual(
            self.sql("SELECT owner, due_date FROM actions"), [("Jane", "2026-02-12")]
        )
        self.c.post("/actions/1/withdraw", {"reason": "not needed"})
        self.c.post("/actions/1/restore")
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])
        _s, _h, body = self.c.request("GET", "/actions/1")
        self.assertIn("reassigned", body)
        self.assertIn("reopened", body)

    def test_worker_edit_employment_type_enum_refused_by_name(self):
        self.import_file("roster", ROSTER)
        base = {
            "employee_id": "E001",
            "job_title": "Carpenter",
            "site_id": "1",
            "hire_date": "2024-01-08",
        }
        # A company name is not an employment_type: refused by name,
        # and the other change in the same save is not saved either.
        status, _h, body = self.c.post(
            "/workers/E001",
            {**base, "full_name": "Omar Changed", "employment_type": "VoltEdge"},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("employment_type", body)
        self.assertIn("VoltEdge", body)
        self.assertIn("employee", body)
        self.assertIn("subcontractor", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql(
                "SELECT full_name, employment_type FROM workers "
                "WHERE employee_id='E001'"
            ),
            [("Omar Hassan", "employee")],
        )
        # Blank is not filled in by guessing either.
        status, _h, body = self.c.post(
            "/workers/E001",
            {**base, "full_name": "Omar Changed", "employment_type": ""},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("employment_type", body)
        self.assertEqual(
            self.sql(
                "SELECT full_name, employment_type FROM workers "
                "WHERE employee_id='E001'"
            ),
            [("Omar Hassan", "employee")],
        )
        # The edit screen offers the two values, not free text.
        _s, _h, body = self.c.request("GET", "/workers/E001")
        self.assertIn("<select name='employment_type'>", body)
        self.assertIn("value='employee'", body)
        self.assertIn("value='subcontractor'", body)
        # Both real values save; case is stored canonically, as on import
        # the value is matched case-insensitively.
        status, _h, _b = self.c.post(
            "/workers/E001",
            {**base, "full_name": "Omar Hassan", "employment_type": "subcontractor"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT employment_type FROM workers WHERE employee_id='E001'"),
            [("subcontractor",)],
        )
        status, _h, _b = self.c.post(
            "/workers/E001",
            {**base, "full_name": "Omar Hassan", "employment_type": "Employee"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT employment_type FROM workers WHERE employee_id='E001'"),
            [("employee",)],
        )

    def test_worker_hours_site_settings_summary_corrections(self):
        self.import_file("roster", ROSTER)
        self.import_file("hours", HOURS)
        self.c.post(
            "/workers/E001",
            {
                "employee_id": "E001",
                "full_name": "Omar Hassan Ali",
                "job_title": "Foreman",
                "site_id": "1",
                "hire_date": "2024-01-08",
                "employment_type": "employee",
            },
        )
        self.assertEqual(
            self.sql("SELECT full_name FROM workers WHERE employee_id='E001'"),
            [("Omar Hassan Ali",)],
        )
        self.c.post("/hours/1/edit", {"hours": "152"})
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE id=1"), [("152",)]
        )
        self.c.post("/hours/2/delete")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(1,)])
        self.c.post("/workers/E002/delete")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])
        # Site with records cannot be deleted; empty site can.
        _s, _h, body = self.c.post("/sites/1/delete")
        self.assertIn("cannot be deleted", body)
        self.c.post(
            "/sites",
            {
                "name": "Empty Yard",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "0",
            },
        )
        self.c.post("/sites/2/delete")
        self.assertEqual(self.sql("SELECT name FROM sites"), [("Riverside Tower",)])
        # Settings corrected.
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co Ltd",
                "import_date_format": "MDY",
                "hours_grain": "worker",
            },
        )
        _s, _h, body = self.c.request("GET", "/settings")
        self.assertIn("Test Co Ltd", body)
        # Summary certification cleared.
        self.c.post(
            "/forms/300a?site=1&year=2026",
            {
                "annual_average_employees": "24",
                "total_hours_worked": "46088",
                "certified_by": "Boss",
                "certified_title": "Owner",
                "certified_phone": "555",
                "certified_date": "2027-01-15",
            },
        )
        self.c.post("/forms/300a?site=1&year=2026", {"form": "clear"})
        self.assertEqual(self.sql("SELECT certified_by FROM annual_summaries"), [("",)])
        _s, _h, body = self.c.request("GET", "/corrections")
        for word in ("edited", "deleted", "certification cleared"):
            self.assertIn(word, body)


if __name__ == "__main__":
    unittest.main()


class DayRunGapTests(unittest.TestCase):
    def test_valid_only_offer_names_lines_and_ita_all_rows(self):
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            c = Client(SitewardApp(db))
            c.post(
                "/settings",
                {
                    "rule_set": "US-OSHA-1904",
                    "company_name": "Test Co",
                    "import_date_format": "DMY",
                    "hours_grain": "worker",
                },
            )
            for name, size in (("Riverside Tower", "21"), ("North Depot", "1")):
                c.post(
                    "/sites",
                    {
                        "name": name,
                        "street_address": "1 Rd",
                        "city": "Austin",
                        "state": "TX",
                        "zip": "78701",
                        "naics_code": "236220",
                        "industry_description": "Construction",
                        "ein_number": "741234567",
                        "size_code": size,
                        "establishment_type": "1",
                        "opened_date": "2026-01-01",
                        "expected_duration": "one_year_or_longer",
                        "log_arrangement": "own_log",
                        "is_establishment": "1",
                    },
                )
            dirty = (
                "employee_id,full_name,job_title,site,hire_date,"
                "employment_type,day_to_day_supervised\n"
                "E001,Omar Hassan,Carpenter,Riverside Tower,"
                "2024-01-08,subcontractor,yes\n"
                "E002,,Welder,Riverside Tower,2024-02-01,employee,yes\n"
            )
            _s, _h, body = c.post(
                "/import/roster",
                {"encoding": "utf-8"},
                files={"file": ("roster.csv", dirty.encode())},
            )
            self.assertIn("lines 2", body)
            self.assertIn("lines 3", body)
            self.assertIn("0 imported", body)
            for site_id, avg, hours in ((1, "24", "46088"), (2, "16", "30712")):
                c.post(
                    f"/forms/300a?site={site_id}&year=2026",
                    {"annual_average_employees": avg, "total_hours_worked": hours},
                )
            _s, _h, body = c.request("GET", "/ita/300a-all.csv?year=2026")
            lines = [ln for ln in body.strip().splitlines() if ln]
            self.assertEqual(len(lines), 3)  # header + 2 establishments
            riverside = next(ln for ln in lines if "Riverside" in ln)
            north = next(ln for ln in lines if "North Depot" in ln)
            self.assertIn(",21,", riverside)
            self.assertIn(",1,1,2026,16,30712,", north)
        finally:
            os.unlink(db)
