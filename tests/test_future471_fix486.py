"""Task 486: breaker-471 future lifecycle dates and huge reasons.

The plan part was covered by task 455 (merged). Remaining: with
today fixed at 2036-06-01 a site could be closed 2099-01-01 and a
company engagement ended 2099-01-01, taking effect decades early,
and closure/reopen reasons of 100471 chars were stored whole.
Hand example: a recorded closure/end date more than 366 days ahead
is refused naming the date (as handover 432 / plan 455), reasons
over 10000 chars are refused naming actual length and limit, all
errors at once, nothing saved; boundary values still save. A ghost
worker on company assign is named (471 minor).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Future471Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2036, 6, 1)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co486",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Beta486",
                "street_address": "1 Beta Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2036-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/companies",
            {"name": "Sub486", "kind": "subcontractor", "contact": "", "scope": ""},
        )

    def sql(self, q):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(q).fetchall()
        finally:
            conn.close()

    def test_site_close_future_and_huge_reason_refused(self):
        _s, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2099-01-01", "closure_reason": "R" * 10001},
        )
        self.assertIn("2099-01-01", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT closed_date,closure_reason FROM sites"), [("", "")]
        )
        # Boundary: near date and a 10000-char reason save exactly.
        status, _h, _b = self.c.post(
            "/sites/1/close",
            {"closed_date": "2036-06-01", "closure_reason": "R" * 10000},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT closed_date,length(closure_reason) FROM sites"),
            [("2036-06-01", 10000)],
        )

    def test_site_reopen_huge_reason_refused(self):
        status, _h, _b = self.c.post(
            "/sites/1/close", {"closed_date": "2036-05-01", "closure_reason": "done486"}
        )
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.c.post("/sites/1/reopen", {"reason": "R" * 10001})
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2036-05-01",)])
        status, _h, _b = self.c.post("/sites/1/reopen", {"reason": "work resumed486"})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])

    def test_company_end_future_and_huge_reason_refused(self):
        _s, _h, body = self.c.post(
            "/companies/1/end", {"ended_date": "2099-01-01", "reason": "R" * 10001}
        )
        self.assertIn("2099-01-01", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(
            self.sql("SELECT ended_date,ended_reason FROM companies"), [("", "")]
        )
        status, _h, _b = self.c.post(
            "/companies/1/end", {"ended_date": "2036-05-01", "reason": "R" * 10000}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT ended_date,length(ended_reason) FROM companies"),
            [("2036-05-01", 10000)],
        )
        _s, _h, body = self.c.post("/companies/1/reopen", {"reason": "R" * 10001})
        self.assertIn("10001", body)
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies"), [("2036-05-01",)]
        )
        status, _h, _b = self.c.post("/companies/1/reopen", {"reason": "back486"})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT ended_date FROM companies"), [("",)])

    def test_company_assign_ghost_worker_named(self):
        _s, _h, body = self.c.post("/companies/1/assign", {"employee_id": "GHOST486"})
        self.assertIn("GHOST486", body)
        self.assertIn("does not exist", body)


if __name__ == "__main__":
    unittest.main()
