"""Removed chemical identifier typo corrected without restoring it.

Hand: today 2027-01-11. Solvent2453 present 20 L and
Paint2453 present 40 L; Glue245O (letter O) 6 kg removed
2027-01-10, so present = 2. Correcting the removed record
to Glue2453 with a reason must keep it removed (present
still 2, removed date/reason stand), name the corrected
identifier on screen and CSV, and refuse a correction with
no reason, changing nothing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalRemovedCorrectWd2453Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Chem Site2453",
                "street_address": "1 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def add(self, name: str, qty: str, unit: str) -> None:
        self.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": name,
                "manufacturer": "Acme2453",
                "hazard_wording": "Flammable2453",
                "work_area": "Store A2453",
                "quantity": qty,
                "unit": unit,
                "sds_revision_date": "",
                "sds_accessible_at": "",
                "container_expiry_date": "",
            },
        )

    def test_removed_identifier_corrected_stays_removed(self) -> None:
        self.add("Solvent2453", "20", "L")
        self.add("Paint2453", "40", "L")
        self.add("Glue245O", "6", "kg")
        conn = sqlite3.connect(self.db)
        glue_id = conn.execute(
            "SELECT id FROM chemicals WHERE product_identifier='Glue245O'"
        ).fetchone()[0]
        conn.close()
        self.post(
            f"/chemicals/{glue_id}/remove",
            {"removed_date": "2027-01-10", "reason": "used up2453"},
        )
        screen = self.get("/chemicals")
        self.assertIn("Glue245O", screen)
        self.assertIn("removed 2027-01-10", screen)

        fields = {
            "product_identifier": "Glue2453",
            "manufacturer": "Acme2453",
            "hazard_wording": "Flammable2453",
            "work_area": "Store A2453",
            "quantity": "6",
            "unit": "kg",
            "sds_accessible_at": "",
            "container_expiry_date": "",
            "reason": "",
        }
        status, _h, body = self.c.post(f"/chemicals/{glue_id}/correct", fields)
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Glue245O", self.get("/chemicals"))

        fields["reason"] = "label reads Glue2453"
        self.post(f"/chemicals/{glue_id}/correct", fields)
        screen = self.get("/chemicals")
        self.assertIn("Glue2453", screen)
        self.assertIn("removed 2027-01-10", screen)
        self.assertIn("used up2453", screen)
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT product_identifier, status FROM chemicals ORDER BY id"
        ).fetchall()
        conn.close()
        self.assertEqual(
            rows,
            [
                ("Solvent2453", "present"),
                ("Paint2453", "present"),
                ("Glue2453", "removed"),
            ],
        )
        self.assertIn("Glue2453", self.get("/chemicals.csv"))


if __name__ == "__main__":
    unittest.main()
