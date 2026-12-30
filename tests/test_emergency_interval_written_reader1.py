"""Emergency card review interval written digits (reader round 17).

Hand expectation: review interval is whole days of at least 1.
- Arabic-Indic zero is zero: refused by name, nothing saved.
- Superscript two is not a decimal number: refused by name,
  nothing saved (not a 500 page).
- 5000 nines puts the next review beyond a recordable date:
  refused by name, nothing saved.
- 3000000 days from verified 2026-12-01 runs past 9999-12-31
  (7973 years is about 2912600 days): refused by name, nothing
  saved, instead of a stored card whose list page crashes.
- 5000 zeros before 30 is the number 30: card records with
  review_interval_days 30, next review due 2026-12-31
  (2026-12-01 plus 30 days).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyIntervalWrittenTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Emergency Interval Site",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_card(self, card_id: str, interval: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/emergency-card",
            {
                "card_id": card_id,
                "site_id": "1",
                "assembly_point": "Gate A",
                "reporting_means": "radio then phone",
                "verified_date": "2026-12-01",
                "verified_by": "Nadia",
                "review_interval_days": interval,
                "notes": "",
            },
        )
        return status, str(body)

    def cards(self) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT card_id, review_interval_days FROM emergency_cards ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_written_interval_read_or_refused_by_name(self) -> None:
        for card_id, interval in (("EC-ZERO", "٠"), ("EC-SUPER", "²")):
            status, body = self.post_card(card_id, interval)
            self.assertIn("not a whole number of days of at least 1", body)
            self.assertFalse(status.startswith("500"), status)
        for card_id, interval in (("EC-HUGE", "9" * 5000), ("EC-FAR", "3000000")):
            status, body = self.post_card(card_id, interval)
            self.assertIn("beyond a recordable date", body)
            self.assertFalse(status.startswith("500"), status)
        status, body = self.post_card("EC-PAD", "0" * 5000 + "30")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.cards(), [("EC-PAD", 30)])
        status, _h, body = self.c.request("GET", "/emergency-card")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2026-12-31", str(body))


if __name__ == "__main__":
    unittest.main()
