"""Chemical container expiring today named on Today.

Hand first, today 2027-01-11:
- Solvent2429 container expiry 2027-01-11 -> expiring today,
  named on Today with site and work area, not yet past.
- Glue2429 expiry 2027-01-12 -> tomorrow, absent from both cards.
- Paint2429 expiry 2027-01-10 -> 1 day past expiry, in the past
  card only.
- Primer2429 no expiry entered -> absent, nothing invented.
Reopening keeps Solvent2429 named; removing it clears only it,
Paint2429 stays past expiry.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalExpiryTodayWd2429Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2429",
                "opened_date": "2026-11-02",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def add(self, product: str, expiry: str) -> None:
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": product,
                "manufacturer": "Acme2429",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A2429",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
                "container_expiry_date": expiry,
            },
        )

    @staticmethod
    def card(today: str, title: str) -> str:
        return today.split(title)[1].split("<div")[0]

    def test_expiring_today_named_on_today_until_removed(self) -> None:
        self.add("Solvent2429", "2027-01-11")
        self.add("Glue2429", "2027-01-12")
        self.add("Paint2429", "2027-01-10")
        self.add("Primer2429", "")

        today = self.get_ok("/")
        expiring = self.card(today, "Chemical containers expiring today")
        self.assertIn("Solvent2429", expiring)
        self.assertIn("Alpha Yard2429", expiring)
        self.assertIn("Store A2429", expiring)
        self.assertIn("2027-01-11", expiring)
        self.assertNotIn("Glue2429", expiring)
        self.assertNotIn("Paint2429", expiring)
        self.assertNotIn("Primer2429", expiring)

        past = self.card(today, "Chemical containers past expiry")
        self.assertIn("Paint2429", past)
        self.assertIn("1 day past expiry", past)
        self.assertNotIn("Solvent2429", past)
        self.assertNotIn("Glue2429", past)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        self.assertIn(
            "Solvent2429",
            self.card(today, "Chemical containers expiring today"),
        )

        self.post_ok(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-11", "reason": "Expiring container removed2429"},
        )
        today = self.get_ok("/")
        expiring = self.card(today, "Chemical containers expiring today")
        self.assertNotIn("Solvent2429", expiring)
        past = self.card(today, "Chemical containers past expiry")
        self.assertIn("Paint2429", past)


if __name__ == "__main__":
    unittest.main()
