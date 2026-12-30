"""Future-date horizon is the user's choice, never an invented limit.

Hand calc: today 2027-04-15. Today + 366 days = 2028-04-15 (2028 is
a leap year and 2028-02-29 is inside the span). Today + 400 days =
2028-05-19. With no horizon chosen in Settings, a site opening
2028-05-19 (400 days ahead, a planned opening) records whole. After
the user chooses a 366-day horizon, that same opening is refused
naming the chosen 366 and nothing saves, while the boundary
2028-04-15 records. Clearing the choice records the far opening
again. A non-number horizon is refused by name and the previous
choice stays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "is_establishment": "1",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
}


class FutureHorizonChoice4553Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_site(self, name, opened):
        return self.c.post("/sites", dict(BASE, name=name, opened_date=opened))

    def test_no_chosen_horizon_far_planned_opening_records(self):
        status, _h, _body = self.post_site("Far4553", "2028-05-19")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT name, opened_date FROM sites"),
            [("Far4553", "2028-05-19")],
        )

    def test_settings_offers_horizon_with_no_default(self):
        status, _h, body = self.c.request("GET", "/settings")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("future_date_horizon_days", body)
        self.assertIn("no default", body)

    def test_chosen_366_refuses_beyond_boundary_and_clear_restores(self):
        status, _h, body = self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.post_site("Far4553", "2028-05-19")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2028-05-19", body)
        self.assertIn("366", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])
        status, _h, body = self.post_site("Edge4553", "2028-04-15")
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.c.post(
            "/settings",
            {
                "future_date_horizon_days": "",
                "clear_future_date_horizon_days": "1",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.post_site("Far4553", "2028-05-19")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(2,)])

    def test_huge_digit_horizon_never_crashes_and_clear_works(self):
        # 5000 digits: past Python's int-string limit, so an
        # unguarded int(raw) 500s every horizon-checked page and
        # even the Settings save that would clear the choice.
        # The page must not crash and must say what is wrong:
        # refused with a readable message, nothing saved.
        status, _h, body = self.c.post(
            "/settings", {"future_date_horizon_days": "9" * 5000}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("must be a whole number of days", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql("SELECT value FROM settings WHERE key='future_date_horizon_days'"),
            [],
        )
        status, _h, _b = self.post_site("Far4553", "2028-05-19")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(1,)])
        status, _h, _b = self.c.post(
            "/settings",
            {
                "future_date_horizon_days": "",
                "clear_future_date_horizon_days": "1",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        # Changing to an ordinary choice works too: +47 days
        # (2027-06-01) is beyond a chosen 30 and refused by name.
        status, _h, _b = self.c.post("/settings", {"future_date_horizon_days": "30"})
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.post_site("Later4553", "2027-06-01")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("30", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(1,)])

    def test_invalid_horizon_refused_previous_choice_kept(self):
        status, _h, _b = self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.c.post("/settings", {"future_date_horizon_days": "abc"})
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("abc", body)
        status, _h, body = self.post_site("Far4553", "2028-05-19")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("366", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(0,)])


if __name__ == "__main__":
    unittest.main()
