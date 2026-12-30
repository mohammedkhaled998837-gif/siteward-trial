"""Task 284: hours-screen edit must refuse more hours than the period
holds for a worker row, exactly as import does (SW-HOURS-EDIT-MAX,
reviewer task 149; branch ward/hours165 fixed it pre-split and was
never merged). February 2028 is a leap month: 29 days = 696 hours.
697 is impossible for one worker and must be refused by name with
nothing changed; a site-total row (no employee) sums many workers
and stays uncapped.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HoursEditMax284Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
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
                "name": "Quarry284",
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
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES(?,1,?,?,?)",
            [
                ("W284-1", "2028-02-01", "2028-02-29", "160"),
                ("", "2028-02-01", "2028-02-29", "5000"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def hours_of(self, entry_id):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT hours FROM hours_entries WHERE id=?", (entry_id,)
        ).fetchone()
        conn.close()
        return row[0]

    def test_worker_edit_above_period_max_refused_named(self):
        _status, _headers, body = self.c.post("/hours/1/edit", {"hours": "697"})
        self.assertIn("696", body)
        self.assertIn("Nothing changed", body)
        self.assertEqual(self.hours_of(1), "160")

    def test_worker_edit_at_period_max_accepted(self):
        self.c.post("/hours/1/edit", {"hours": "696"})
        self.assertEqual(self.hours_of(1), "696")

    def test_site_total_row_not_capped(self):
        self.c.post("/hours/2/edit", {"hours": "6000"})
        self.assertEqual(self.hours_of(2), "6000")


if __name__ == "__main__":
    unittest.main()
