"""Removed chemical batch corrected while a present batch stands.

Hand: today 2027-01-11. Solvent1050S1 batch A 20 L present,
removed 2027-01-08 used up (present 0, removed 1); batch B of the
same product 15 L registered present again (present 1, removed 1,
present quantity 15 L). Correcting removed batch A's manufacturer
to Acme Chemicals1050S1 must stand, A stays removed, present stays
1. Control: correcting present batch B's identifier to Paint1050S1
while a present Paint1050S1 40 L stands is refused; present 2,
removed 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalRemovedBatchCorrectWatchdog1050s1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Alpha1050S1",
                "street_address": "1 Dock Rd",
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

    def add(self, name: str, qty: str) -> int:
        self.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": name,
                "manufacturer": "Acme1050S1",
                "hazard_wording": "Flammable1050S1",
                "work_area": "Store1050S1",
                "quantity": qty,
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
                "container_expiry_date": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row_id = conn.execute(
            "SELECT MAX(id) FROM chemicals WHERE product_identifier=?", (name,)
        ).fetchone()[0]
        conn.close()
        return int(row_id)

    def rows(self) -> list[tuple[str, str, str, str]]:
        conn = sqlite3.connect(self.db)
        out = conn.execute(
            "SELECT product_identifier, manufacturer, quantity, status"
            " FROM chemicals ORDER BY id"
        ).fetchall()
        conn.close()
        return [(str(a), str(b), str(c), str(d)) for a, b, c, d in out]

    def test_removed_batch_corrected_beside_present_batch(self) -> None:
        batch_a = self.add("Solvent1050S1", "20")
        self.post(
            f"/chemicals/{batch_a}/remove",
            {"removed_date": "2027-01-08", "reason": "used up1050s1"},
        )
        batch_b = self.add("Solvent1050S1", "15")
        self.add("Paint1050S1", "40")
        self.assertEqual(
            self.rows(),
            [
                ("Solvent1050S1", "Acme1050S1", "20", "removed"),
                ("Solvent1050S1", "Acme1050S1", "15", "present"),
                ("Paint1050S1", "Acme1050S1", "40", "present"),
            ],
        )

        fields = {
            "product_identifier": "Solvent1050S1",
            "manufacturer": "Acme Chemicals1050S1",
            "hazard_wording": "Flammable1050S1",
            "work_area": "Store1050S1",
            "quantity": "20",
            "unit": "L",
            "sds_accessible_at": "",
            "container_expiry_date": "",
            "reason": "label reads Acme Chemicals",
        }
        self.post(f"/chemicals/{batch_a}/correct", fields)
        self.assertEqual(
            self.rows(),
            [
                ("Solvent1050S1", "Acme Chemicals1050S1", "20", "removed"),
                ("Solvent1050S1", "Acme1050S1", "15", "present"),
                ("Paint1050S1", "Acme1050S1", "40", "present"),
            ],
        )
        screen = self.get("/chemicals")
        self.assertIn("Acme Chemicals1050S1", screen)
        self.assertIn("removed 2027-01-08", screen)
        self.assertIn("Acme Chemicals1050S1", self.get("/chemicals.csv"))

        fields["product_identifier"] = "Paint1050S1"
        fields["manufacturer"] = "Acme1050S1"
        fields["quantity"] = "15"
        fields["reason"] = "wrong identifier typed"
        status, _h, body = self.c.post(f"/chemicals/{batch_b}/correct", fields)
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("already present", str(body))
        self.assertEqual(self.rows()[1][0], "Solvent1050S1")


if __name__ == "__main__":
    unittest.main()
