"""Independent-review blockers B1-B3 and minors, fixed test-first."""

import os
import sqlite3
import tempfile
import unittest

from siteward import importing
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


class ReviewFixTests(unittest.TestCase):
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

    def corrections(self):
        _s, _h, body = self.c.request("GET", "/corrections")
        return body

    def incident_fields(self, **over):
        fields = {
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
        }
        fields.update(over)
        return fields

    # B1 -----------------------------------------------------------------
    def test_b1_establishment_asked_not_pre_ticked(self):
        _s, _h, body = self.c.request("GET", "/sites")
        self.assertNotIn("checked", body.split("is_establishment")[1][:80])
        self.assertIn("— choose —", body)
        # Unanswered: refused server-side, nothing saved.
        _s, _h, body = self.c.post("/sites", {"name": "North Depot"})
        self.assertIn("own establishment", body)
        self.assertEqual(self.sql("SELECT name FROM sites"), [("Riverside Tower",)])
        # Explicit no is stored as no.
        self.c.post(
            "/sites",
            {
                "name": "North Depot",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "0",
            },
        )
        self.assertEqual(
            self.sql("SELECT is_establishment FROM sites WHERE name='North Depot'"),
            [(0,)],
        )

    def test_b1_incident_site_type_days_start_unchosen(self):
        self.import_file("roster", ROSTER)
        _s, _h, body = self.c.request("GET", "/incidents/new")
        self.assertIn("<option value=''>— choose —</option>", body)
        self.assertIn("name='days_away' min='0' value=''", body)
        self.assertIn("name='restriction_days' min='0' value=''", body)
        for over, needle in (
            ({"site_id": ""}, "Choose a site"),
            ({"case_type": ""}, "injury/illness type"),
            ({"days_away": ""}, "Days away"),
            ({"restriction_days": ""}, "Restriction days"),
        ):
            _s, _h, body = self.c.post("/incidents/new", self.incident_fields(**over))
            self.assertIn(needle, body, over)
            self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(0,)])

    # B2 -----------------------------------------------------------------
    def test_b2_employee_id_corrected_hours_and_case_move(self):
        self.import_file("roster", ROSTER)
        self.import_file("hours", HOURS)
        self.c.post("/incidents/new", self.incident_fields())
        _s, _h, body = self.c.request("GET", "/workers/E001")
        self.assertIn("name='employee_id'", body)
        self.assertIn("value='E001'", body)
        status, _h, _b = self.c.post(
            "/workers/E001",
            {
                "employee_id": "E009",
                "full_name": "Omar Hassan",
                "job_title": "Carpenter",
                "site_id": "1",
                "hire_date": "2024-01-08",
                "employment_type": "employee",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT employee_id FROM workers ORDER BY employee_id"),
            [("E002",), ("E009",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT employee_id, hours FROM hours_entries WHERE employee_id='E009'"
            ),
            [("E009", "160")],
        )
        self.assertEqual(
            self.sql("SELECT worker_employee_id FROM incidents"), [("E009",)]
        )
        body = self.corrections()
        self.assertIn("E001 -&gt; E009", body)
        # Duplicate and empty IDs are refused, nothing changes.
        _s, _h, body = self.c.post(
            "/workers/E009",
            {"employee_id": "E002", "full_name": "Omar Hassan", "site_id": "1"},
        )
        self.assertIn("already", body)
        _s, _h, body = self.c.post(
            "/workers/E009",
            {"employee_id": "", "full_name": "Omar Hassan", "site_id": "1"},
        )
        self.assertIn("Employee ID is required", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='E009'"), [(1,)]
        )

    # B3 -----------------------------------------------------------------
    def test_b3_300a_superseded_certifier_stays_visible(self):
        base = {
            "annual_average_employees": "24",
            "total_hours_worked": "46088",
            "certified_title": "Owner",
            "certified_phone": "555",
            "certified_date": "2027-01-15",
        }
        self.c.post(
            "/forms/300a?site=1&year=2026", dict(base, certified_by="First Exec")
        )
        self.c.post(
            "/forms/300a?site=1&year=2026", dict(base, certified_by="Second Exec")
        )
        body = self.corrections()
        self.assertIn("First Exec", body)
        self.assertIn("Second Exec", body)
        self.c.post("/forms/300a?site=1&year=2026", {"form": "clear"})
        self.assertIn("certification cleared", self.corrections())
        self.assertIn("Second Exec", self.corrections())

    def test_b3_case_settings_site_observation_corrections_audited(self):
        self.import_file("roster", ROSTER)
        self.c.post("/incidents/new", self.incident_fields())
        self.c.post(
            "/incidents/1/edit",
            self.incident_fields(
                description="Sprained ankle, bandaged",
                days_away="0",
                restricted="",
                restriction_days="0",
            ),
        )
        body = self.corrections()
        self.assertIn("incident", body)
        self.assertIn("recordable", body)
        self.assertIn("not recordable", body)
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co Ltd",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        body = self.corrections()
        self.assertIn("settings", body)
        self.assertIn("Test Co -&gt; Test Co Ltd", body)
        self.c.post(
            "/sites/1",
            {
                "name": "Riverside Tower West",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        body = self.corrections()
        self.assertIn("site", body)
        self.assertIn("Riverside Tower -&gt; Riverside Tower West", body)
        self.c.post(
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
        )
        self.c.post("/observations/1/close", {"closure_note": "Guardrail installed"})
        body = self.corrections()
        self.assertIn("observation", body)
        self.assertIn("closed", body)
        self.assertIn("Guardrail installed", body)

    # Minors ---------------------------------------------------------------
    def test_minor_unknown_csv_columns_named(self):
        _rows, errors, _d = importing.parse_roster(
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type,nickname\n"
            "E001,Omar,Carpenter,Riverside Tower,2024-01-08,employee,O\n",
            site_names={"Riverside Tower"},
            slash_format="DMY",
        )
        self.assertTrue(any("nickname" in e for e in errors), errors)
        _rows, errors, _d = importing.parse_hours(
            "employee_id,site,period_start,period_end,hours_worked,notes\n"
            "E001,Riverside Tower,2026-01-01,2026-01-31,160,x\n",
            site_names={"Riverside Tower"},
            employee_ids={"E001"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        self.assertTrue(any("notes" in e for e in errors), errors)

    def test_minor_non_finite_hours_rejected(self):
        for value in ("NaN", "Infinity", "-Infinity"):
            rows, errors, _d = importing.parse_hours(
                "employee_id,site,period_start,period_end,hours_worked\n"
                f"E001,Riverside Tower,2026-01-01,2026-01-31,{value}\n",
                site_names={"Riverside Tower"},
                employee_ids={"E001"},
                existing_keys=set(),
                slash_format="DMY",
                grain="worker",
            )
            self.assertEqual(rows, [], value)
            self.assertTrue(
                any("not a plain number" in e and value in e for e in errors),
                (value, errors),
            )
        self.import_file("roster", ROSTER)
        self.import_file("hours", HOURS)
        _s, _h, body = self.c.post("/hours/1/edit", {"hours": "Infinity"})
        self.assertIn("Nothing changed", body)
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE id=1"), [("160",)]
        )

    def test_minor_privacy_list_screen_and_301_note(self):
        self.import_file("roster", ROSTER)
        self.c.post(
            "/incidents/new",
            self.incident_fields(
                description="Needlestick from contaminated sharp",
                privacy_case="1",
                days_away="0",
                restricted="",
                restriction_days="0",
                medical_beyond_first_aid="1",
            ),
        )
        _s, _h, log = self.c.request("GET", "/forms/300?site=1&year=2026")
        self.assertIn("Privacy Case", log)
        self.assertNotIn("Omar Hassan", log)
        _s, _h, year = self.c.request("GET", "/year?site=1&year=2026")
        self.assertIn("/forms/privacy-list?site=1", year)
        _s, _h, body = self.c.request("GET", "/forms/privacy-list?site=1&year=2026")
        self.assertIn("confidential", body.lower())
        self.assertIn("2026-01", body)
        self.assertIn("Omar Hassan", body)
        self.assertIn("1904.29", body)
        _s, _h, body = self.c.request("GET", "/incidents/1/301")
        self.assertIn("Privacy-concern case", body)


if __name__ == "__main__":
    unittest.main()
