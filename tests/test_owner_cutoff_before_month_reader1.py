"""Owner report cutoff before its month refused (real day).

Hand expectation, today pinned 2027-05-03: issuing April 2027
(period 2027-04-01 to 2027-04-30) with a data cutoff of
2027-03-31, the day before the month begins, cannot cover any
April data, so it is refused naming both dates and owner reports
stay exactly 0. A cutoff on 2027-04-30, the last day of the
month, still issues exactly 1 version (a cutoff inside the
month does not cover the frozen whole-month figures).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OwnerCutoffBeforeMonthReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))

    def tearDown(self):
        os.unlink(self.db)

    def owner_count(self):
        conn = sqlite3.connect(self.db)
        count = conn.execute(
            "SELECT COUNT(*) FROM issued_reports WHERE kind='owner'"
        ).fetchone()[0]
        conn.close()
        return count

    def issue(self, cutoff):
        return self.c.post(
            "/reports/owner/issue",
            {
                "month": "2027-04",
                "site": "all",
                "issuer": "Layla Mansour",
                "cutoff": cutoff,
                "narrative_choice": "none",
                "narrative": "",
                "names_choice": "no",
                "reason": "",
            },
        )

    def test_cutoff_before_month_refused(self):
        status, _h, body = self.issue("2027-03-31")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027-03-31", body)
        self.assertIn("2027-04-01", body)
        self.assertEqual(self.owner_count(), 0)

        status, _h, body = self.issue("2027-04-30")
        self.assertTrue(status.startswith("303"), (status, body[-500:]))
        self.assertEqual(self.owner_count(), 1)


if __name__ == "__main__":
    unittest.main()
