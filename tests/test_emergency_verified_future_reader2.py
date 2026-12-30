"""Emergency card verified after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): numbers
verified 2027-01-12 -- tomorrow, the usual one-day typo -- records
a verification nobody has done yet and, at a 30-day review
interval, pushes the next review to 2027-02-11 instead of
2027-02-10. It must be refused naming verified_date and today,
nothing saved, on create and on correction alike. The same card
verified today, 2027-01-11, is accepted and stored once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FORM = {
    "card_id": "EC-2027-01",
    "site_id": "1",
    "assembly_point": "North gate",
    "reporting_means": "Radio channel 4",
    "verified_by": "Dana Safety",
    "review_interval_days": "30",
    "notes": "",
}


class EmergencyVerifiedFutureReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Emergency Site Reader2",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_verification_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/emergency-card", dict(FORM, verified_date="2027-01-12")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("verified_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM emergency_cards")[0][0], 0)

        status, _h, body = self.c.post(
            "/emergency-card", dict(FORM, verified_date="2027-01-11")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT card_id, verified_date FROM emergency_cards"),
            [("EC-2027-01", "2027-01-11")],
        )

        # Correction to tomorrow is refused the same way, card kept.
        status, _h, body = self.c.post(
            "/emergency-card/1",
            {
                "form": "correct",
                "assembly_point": "North gate",
                "reporting_means": "Radio channel 4",
                "verified_date": "2027-01-12",
                "verified_by": "Dana Safety",
                "review_interval_days": "30",
                "reason": "Re-verified numbers",
                "actor": "Dana Safety",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("verified_date", body)
        self.assertEqual(
            self.sql("SELECT verified_date FROM emergency_cards"),
            [("2027-01-11",)],
        )


if __name__ == "__main__":
    unittest.main()
