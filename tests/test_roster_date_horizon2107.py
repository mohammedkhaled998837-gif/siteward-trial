"""Roster import must obey the worker edit screen's date guards.

Hand calc: today 2028-06-15. today+366 days = 2029-06-16 (the span
2028-06-15 -> 2029-06-15 is 365 days; no Feb 29 inside it), so a
hire on 2029-06-16 imports and 2029-06-17 is refused. A hire in
2099 with a date_of_birth in 2098 is refused naming both fields.
Stored workers at the end = 1 (the boundary row only).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,employment_type\n"
)


class RosterDateHorizonTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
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
                "name": "Riverside2107",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def workers(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT employee_id, hire_date FROM workers ORDER BY employee_id"
        ).fetchall()
        conn.close()
        return rows

    def import_roster(self, row):
        return self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", (HEADER + row).encode())},
        )

    def test_wrong_year_hire_and_future_dob_refused_by_line(self):
        _s, _h, body = self.import_roster(
            "E2107A,Nadia2107,Carpenter,Riverside2107,2099-01-01,2098-01-01,employee\n"
        )
        self.assertIn("hire_date", body)
        self.assertIn("2099-01-01", body)
        self.assertIn("date_of_birth", body)
        self.assertIn("2098-01-01", body)
        self.assertEqual(self.workers(), [])

    def test_boundary_hire_imports_and_one_day_past_refused(self):
        __s, _h, body = self.import_roster(
            "E2107B,Omar2107,Rigger,Riverside2107,2029-06-16,1990-01-01,employee\n"
        )
        self.assertEqual(self.workers(), [("E2107B", "2029-06-16")], body)
        __s, _h, body = self.import_roster(
            "E2107C,Lina2107,Rigger,Riverside2107,2029-06-17,1990-01-01,employee\n"
        )
        self.assertIn("2029-06-17", body)
        self.assertEqual(self.workers(), [("E2107B", "2029-06-16")])


if __name__ == "__main__":
    unittest.main()
