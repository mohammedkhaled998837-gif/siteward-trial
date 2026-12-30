"""Imports must not assign new work to a company whose engagement
has ended, and an hours correction must be a plain number.

A roster row hiring a worker into a company after its engagement
ended, or a permit starting after its company ended, is refused by
name and imports nothing — the screen assignment already refuses
this, the import paths did not. A historical record from before
the engagement ended can still be recorded, like a permit that
started before its site closed. An hours edit in exponent or
underscore notation ('1e2', '1_0') is refused naming the entry,
never silently read as a different-looking number.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,"
    "date_of_birth,sex,employment_type,"
    "day_to_day_supervised,company\n"
)
PERMITS = (
    "permit_id,type,site,location,company_id,issued_by,"
    "starts_at,ends_at,state,workers,controls,closed_at,"
    "close_note\n"
)


class EndedCompany715Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1)))
        self.c.request("GET", "/")
        status, _h, body = self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Fix720 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina720",
                "safety_manager_since": "2046-01-01",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Quay720",
                "opened_date": "2046-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "Sub720",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel720",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body))
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub720'")[0][0]
        status, _h, body = self.c.post(
            f"/companies/{self.cid}/end",
            {"ended_date": "2046-02-01", "reason": "done720"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body))
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=?", (self.cid,)),
            [("2046-02-01",)],
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, args=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, args).fetchall()
        conn.close()
        return rows

    def import_roster(self, row):
        return self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster720.csv", (ROSTER + row).encode())},
        )

    def test_roster_hire_after_company_ended_refused(self):
        _status, _h, body = self.import_roster(
            "W720-90,Sub Worker720,Welder,Quay720,2046-03-01,"
            "2001-07-08,M,subcontractor,yes,sub720\n"
        )
        self.assertIn("0 imported", body)
        self.assertIn("Sub720", body)
        self.assertIn("2046-02-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W720-90'"), [(0,)]
        )

    def test_roster_hire_before_company_ended_recorded(self):
        _status, _h, body = self.import_roster(
            "W720-91,Old Worker720,Welder,Quay720,2046-01-15,"
            "2001-07-08,M,subcontractor,yes,Sub720\n"
        )
        self.assertEqual(
            self.sql("SELECT company_id FROM workers WHERE employee_id='W720-91'"),
            [(self.cid,)],
            body,
        )

    def import_permit(self, row):
        return self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits720.csv", (PERMITS + row).encode())},
        )

    def seed_worker(self):
        _status, _h, body = self.import_roster(
            "W720-01,Worker720,Welder,Quay720,2046-01-15,"
            "2001-07-08,M,subcontractor,yes,Sub720\n"
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM workers WHERE employee_id='W720-01'"),
            [(1,)],
            body,
        )

    def test_permit_starting_after_company_ended_refused(self):
        self.seed_worker()
        _status, _h, body = self.import_permit(
            "P720-END,hot_work,Quay720,Bay720,Sub720,Dina720,"
            "2046-03-02T08:00,2046-03-02T16:00,open,W720-01,"
            "watch720,,\n"
        )
        self.assertIn("0 imported", body)
        self.assertIn("Sub720", body)
        self.assertIn("2046-02-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE permit_id='P720-END'"), [(0,)]
        )

    def test_permit_started_before_company_ended_recorded(self):
        self.seed_worker()
        _status, _h, body = self.import_permit(
            "P720-OLD,hot_work,Quay720,Bay720,Sub720,Dina720,"
            "2046-01-20T08:00,2046-01-20T16:00,closed,W720-01,"
            "watch720,2046-01-20T16:00,done\n"
        )
        self.assertEqual(
            self.sql("SELECT company_id FROM permits WHERE permit_id='P720-OLD'"),
            [("Sub720",)],
            body,
        )

    def test_hours_edit_exponent_and_underscore_refused(self):
        self.seed_worker()
        hours = (
            "employee_id,site,period_start,period_end,"
            "hours_worked\n"
            "W720-01,Quay720,2046-01-15,2046-02-11,40\n"
        )
        _status, _h, body = self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours720.csv", hours.encode())},
        )
        entry = self.sql(
            "SELECT id, hours FROM hours_entries WHERE employee_id='W720-01'"
        )
        self.assertEqual(len(entry), 1, body)
        entry_id, before = entry[0]
        for bad in ("1e2", "1_0", "1E2", ".5e1"):
            _status, _h, body = self.c.post(f"/hours/{entry_id}/edit", {"hours": bad})
            self.assertIn(bad, body)
            self.assertIn("Nothing changed", body)
            self.assertEqual(
                self.sql("SELECT hours FROM hours_entries WHERE id=?", (entry_id,)),
                [(before,)],
            )
        status, _h, _body = self.c.post(f"/hours/{entry_id}/edit", {"hours": "41.5"})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE id=?", (entry_id,)),
            [("41.5",)],
        )


if __name__ == "__main__":
    unittest.main()
