"""Chemical board counts a respelled place and unit once.

Hand calculation first (today 2027-01-11):
- Site A158000 / "Store 158000": Solvent158000 12.5 L SDS on file,
  Powder158000 3 kg SDS on file.
- Same place respelled "store  158000": Paint158000 2.5 l (unit
  respelled), SDS missing.
- Site A158000 / Yard158000: Fuel158000 40 L SDS on file.
Expected: places 2, present 4, SDS missing 1, removed 0; Store
3 present, missing 1, totals 15 L (12.5 + 2.5) and 3 kg; Yard
1 present, 40 L. CSV header + 3 rows, present counts sum 4.
Removing Paint158000 on the chemicals screen: present 3, SDS
missing 0, places 2, Store total 12.5 L.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SDS = b"%PDF-1.4 fake sds bytes158000"
SITE = {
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
}


class ChemicalBoardRespelledWd158000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post("/sites", {"name": "Site A158000", **SITE})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.add("Solvent158000", "Store 158000", "12.5", "L", sds=True)
        self.add("Paint158000", "store  158000", "2.5", "l")
        self.add("Powder158000", "Store 158000", "3", "kg", sds=True)
        self.add("Fuel158000", "Yard158000", "40", "L", sds=True)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def add(
        self, product: str, area: str, qty: str, unit: str, sds: bool = False
    ) -> None:
        files = {"sds_file": (f"{product}-sds.pdf", SDS)} if sds else None
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": product,
                "manufacturer": "Acme158000",
                "hazard_wording": "Flammable liquid",
                "work_area": area,
                "quantity": qty,
                "unit": unit,
                "sds_revision_date": "2026-06-01",
                "sds_accessible_at": "Site office158000",
            },
            files=files,
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_place_and_unit_count_once(self) -> None:
        body = self.get_ok("/chemical-board")
        self.assertIn("Present: 4", body)
        self.assertIn("SDS missing: 1", body)
        self.assertIn("removed: 0", body)
        self.assertIn("storage places: 2", body)
        self.assertIn("15 L", body)
        self.assertIn("3 kg", body)
        self.assertIn("40 L", body)
        self.assertEqual(body.count("Store 158000"), 1)

        rows = list(csv.reader(io.StringIO(self.get_ok("/chemical-board.csv"))))
        self.assertEqual(len(rows), 4)  # header + Store L, Store kg, Yard L
        present = sum(int(r[2]) for r in rows[1:] if r[2])
        self.assertEqual(present, 4)
        flat = ["|".join(r) for r in rows]
        self.assertTrue(any("Store 158000" in r and "|15|L" in r for r in flat), flat)
        self.assertTrue(any("Store 158000" in r and "|3|kg" in r for r in flat), flat)
        self.assertTrue(any("Yard158000" in r and "|40|L" in r for r in flat), flat)

        conn = sqlite3.connect(self.db)
        paint = conn.execute(
            "SELECT id FROM chemicals WHERE product_identifier='Paint158000'"
        ).fetchone()[0]
        conn.close()
        status, _h, resp = self.c.post(
            f"/chemicals/{paint}/remove",
            {"removed_date": "2027-01-11", "reason": "Used up158000"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/chemical-board")
        self.assertIn("Present: 3", body)
        self.assertIn("SDS missing: 0", body)
        self.assertIn("storage places: 2", body)
        self.assertIn("12.5 L", body)
