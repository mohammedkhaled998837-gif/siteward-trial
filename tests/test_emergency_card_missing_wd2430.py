"""Open site with no emergency card named on Today (wd2430).

Hand expectation, written before running. Today 2027-01-11.
Alpha2430 opened 2026-12-01, still open, no card: 41 days since
opening, named on Today until a card is recorded. Beta2430 has
card EC-2430 verified 2027-01-10, interval 90 days, review due
2027-04-10: absent. Creating Alpha's card EC-2430A verified
2027-01-11, interval 90 (due 2027-04-11), clears the name.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EmergencyCardMissingWd2430Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        for name in ("Alpha2430", "Beta2430"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.card("EC-2430", "2", "2027-01-10")

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def card(self, card_id, site_id, verified):
        self.post_ok(
            "/emergency-card",
            {
                "card_id": card_id,
                "site_id": site_id,
                "assembly_point": "Gate2430",
                "reporting_means": "radio then phone2430",
                "verified_date": verified,
                "verified_by": "Nadia2430",
                "review_interval_days": "90",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM emergency_cards WHERE card_id=?", (card_id,)
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/emergency-card/{pk}",
            {
                "form": "add_contact",
                "contact_id": f"CT-{card_id}",
                "person_name": f"Person {card_id}",
                "role": "warden2430",
                "phone": "0100-2430",
                "duty_note": "",
            },
        )

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_open_site_without_card_on_today_until_card_recorded(self):
        body = self.today()
        self.assertIn("Sites with no emergency card", body)
        self.assertIn("Alpha2430", body)
        self.assertIn("2026-12-01", body)
        self.assertIn("41 days since opening", body)
        self.assertNotIn("Beta2430", body)

        body = self.today(self.client())
        self.assertIn("Alpha2430", body)

        self.card("EC-2430A", "1", "2027-01-11")
        body = self.today()
        self.assertNotIn("Alpha2430", body)


if __name__ == "__main__":
    unittest.main()
