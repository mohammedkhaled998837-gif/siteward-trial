"""Huge written horizon/window days on the boards.

Expected by hand: 5000 zeros before 30 is the number 30, so the
trainer board at 2026-12-30 reads "horizon 30 days" and the
induction board reads its within window as 30. 5000 nines is
more days than any board can count: refused by name with the
digit count, no counts shown, never a 500 page. A superscript
two is not a whole number of days and is refused by name.
Training state by hand: expiry 2027-01-29 is 30 days after
2026-12-30 (1 day to 2026-12-31, then 29), so horizon 30 and
horizon 99999999 both read expiring, horizon 29 reads current;
the huge horizon must not overflow the calendar.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward import rules
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class BoardHugeDaysReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self):
        os.unlink(self.db)

    def test_huge_written_days_refused_or_read_as_written(self):
        padded = "0" * 5000 + "30"
        status, _h, body = self.c.request(
            "GET", f"/trainer-board?asof=2026-12-30&horizon_days={padded}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("horizon 30 days", body)
        status, _h, body = self.c.request(
            "GET", f"/induction-board?asof=2026-12-30&within={padded}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("expiring within 30 days", body)
        huge = "9" * 5000
        status, _h, body = self.c.request(
            "GET", f"/trainer-board?asof=2026-12-30&horizon_days={huge}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("horizon_days has 5000 digits", body)
        self.assertIn("No counts are shown", body)
        status, _h, body = self.c.request(
            "GET", f"/induction-board?asof=2026-12-30&within={huge}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("within has 5000 digits", body)
        self.assertIn("No counts are shown", body)
        status, _h, body = self.c.request(
            "GET", "/trainer-board?asof=2026-12-30&horizon_days=²"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("is not a whole number of days", body)
        record = {
            "expiry_kind": "card_expiry",
            "expiry_or_review_date": "2027-01-29",
            "trigger_date": "",
        }
        asof = date(2026, 12, 30)
        self.assertEqual(rules.training_state(record, asof, 30), "expiring")
        self.assertEqual(rules.training_state(record, asof, 99999999), "expiring")
        self.assertEqual(rules.training_state(record, asof, 29), "current")


if __name__ == "__main__":
    unittest.main()
