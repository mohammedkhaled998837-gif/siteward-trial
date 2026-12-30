"""Site opening date wrong-year guard.

Creating or editing a site with opened_date decades ahead stores an
establishment that opens in 2099, and every real record then predates
opening and is refused. The opening date gets the same 366-day
recorded-date horizon as site closure. Hand calc: today 2027-04-15
+ 366 days = 2028-04-15 (allowed boundary); 2028-04-16 and
2099-01-01 are refused by name, saving nothing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "name": "Quay2111",
    "is_establishment": "1",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
}


class SiteOpenedHorizon2111Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_site(self, opened, path="/sites"):
        return self.c.post(path, dict(BASE, opened_date=opened))

    def test_far_future_opening_refused_nothing_saved(self):
        status, _h, body = self.post_site("2099-01-01")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2099-01-01", body)
        self.assertIn("366", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])

    def test_boundary_366_days_allowed_next_day_refused(self):
        status, _h, body = self.post_site("2028-04-16")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2028-04-16", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])
        status, _h, _b = self.post_site("2028-04-15")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT name, opened_date FROM sites"),
            [("Quay2111", "2028-04-15")],
        )

    def test_edit_to_far_future_opening_refused_old_date_kept(self):
        status, _h, _b = self.post_site("2027-04-01")
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.post_site("2099-01-01", path="/sites/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2099-01-01", body)
        self.assertEqual(
            self.sql("SELECT opened_date FROM sites WHERE id=1"),
            [("2027-04-01",)],
        )


if __name__ == "__main__":
    unittest.main()
