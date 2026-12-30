"""A huge chosen future horizon must refuse nothing, not crash.

Hand calc: today 2026-12-30, entered 2027-01-01 is 2 days ahead.
A chosen horizon of 3,652,059 days (the capped reading of a huge
digit choice in store_settings) is far beyond 2, so no refusal.
Computing today + 3,652,059 days overflows the calendar
(OverflowError), so the comparison must not build that date.
Boundary kept: a chosen 1-day horizon still refuses 2027-01-01,
naming the 1.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp


class HorizonOverflowReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.app = SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30))

    def tearDown(self):
        os.unlink(self.db)

    def test_huge_horizon_refuses_nothing_and_does_not_crash(self):
        self.assertIsNone(
            self.app._too_far_future(
                "incident_date", "2027-01-01", 3652059, "it cannot have happened"
            )
        )

    def test_small_horizon_still_refuses_by_name(self):
        problem = self.app._too_far_future(
            "incident_date", "2027-01-01", 1, "it cannot have happened"
        )
        self.assertIsNotNone(problem)
        self.assertIn("more than 1 days", problem or "")


if __name__ == "__main__":
    unittest.main()
