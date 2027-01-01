"""Chemical container past its entered expiry date named on Today.

Hand first, today 2027-01-11:
- Solvent2385 container expiry entered 2027-01-08 -> 3 days past
  expiry, named on Today with site and work area.
- Glue2385 container expiry 2027-02-20 -> not past, absent.
- Paint2385 no expiry entered -> absent, nothing invented.
Reopening keeps Solvent2385 named; removing it from the site
clears only it. The chemicals screen and CSV name the expiry.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalExpiryMorningWd2385Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2385",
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
                "manufacturer": "Acme2385",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A2385",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
                "container_expiry_date": expiry,
            },
        )

    def test_past_expiry_named_on_today_until_removed(self) -> None:
        self.add("Solvent2385", "2027-01-08")
        self.add("Glue2385", "2027-02-20")
        self.add("Paint2385", "")

        today = self.get_ok("/")
        self.assertIn("Chemical containers past expiry", today)
        self.assertIn("Solvent2385", today)
        self.assertIn("Alpha Yard2385", today)
        self.assertIn("Store A2385", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("3 days past expiry", today)
        card = today.split("Chemical containers past expiry")[1].split("<div")[0]
        self.assertNotIn("Glue2385", card)
        self.assertNotIn("Paint2385", card)

        screen = self.get_ok("/chemicals")
        self.assertIn("container expiry 2027-01-08", screen)
        csv_body = self.get_ok("/chemicals.csv")
        self.assertIn("container_expiry_date", csv_body)
        self.assertIn("2027-01-08", csv_body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Solvent2385", self.get_ok("/"))

        self.post_ok(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-11", "reason": "Expired container removed2385"},
        )
        today = self.get_ok("/")
        card = today.split("Chemical containers past expiry")[1].split("<div")[0]
        self.assertNotIn("Solvent2385", card)


if __name__ == "__main__":
    unittest.main()
