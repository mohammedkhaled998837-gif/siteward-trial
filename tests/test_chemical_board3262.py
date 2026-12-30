"""Chemical storage board: present chemicals by storage place.

Hand calculation first:
- Site A / Store 1: Solvent3262 12.5 L SDS on file, Paint3262
  2.5 L SDS missing, Powder3262 3 kg SDS on file. Present 3,
  SDS missing 1 (Paint3262 named), totals 15 L and 3 kg, kept
  separate by entered unit, never added across units.
- Site A / Yard: Fuel3262 40 L SDS on file. Present 1, missing 0,
  total 40 L.
- Site B / Store 1: Glue3262 no quantity entered, SDS missing.
  Present 1, missing 1, no quantity total claimed for it.
- Removed: Thinner3262 9 L at Site A / Store 1. Removed 1, and it
  is in no place count and no total.
Board totals: present 5, SDS missing 2, removed 1, places 3.
CSV: header + 4 rows (Store 1 L, Store 1 kg, Yard L, Site B
no-quantity), formula-leading place name escaped.
Attaching Paint3262's SDS on the chemicals screen: missing 2 -> 1.
Removing Fuel3262 on the chemicals screen: present 5 -> 4,
removed 1 -> 2, and the Yard place leaves the board.
No threshold or limit is claimed: quantities and places are as
entered (29 CFR 1910.1200 sets no storage quantity limit here).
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

SDS = b"%PDF-1.4 fake sds bytes3262"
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


class ChemicalBoard3262Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Site A3262", "Site B3262"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.add("1", "Solvent3262", "=Store 1", "12.5", "L", sds=True)
        self.add("1", "Paint3262", "=Store 1", "2.5", "L")
        self.add("1", "Powder3262", "=Store 1", "3", "kg", sds=True)
        self.add("1", "Fuel3262", "Yard", "40", "L", sds=True)
        self.add("2", "Glue3262", "Store 1", "", "")
        self.add("1", "Thinner3262", "=Store 1", "9", "L", sds=True)
        thinner = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Thinner3262'"
        )[0][0]
        status, _h, body = self.c.post(
            f"/chemicals/{thinner}/remove",
            {"removed_date": "2027-01-10", "reason": "Returned3262"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def add(
        self,
        site: str,
        product: str,
        area: str,
        qty: str,
        unit: str,
        sds: bool = False,
    ) -> None:
        files = {"sds_file": (f"{product}-sds.pdf", SDS)} if sds else None
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": site,
                "product_identifier": product,
                "manufacturer": "Acme3262",
                "hazard_wording": "Flammable liquid",
                "work_area": area,
                "quantity": qty,
                "unit": unit,
                "sds_revision_date": "2026-06-01",
                "sds_accessible_at": "Site office3262",
            },
            files=files,
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_places_totals_csv_and_screen_moves(self) -> None:
        body = self.get_ok("/chemical-board")
        self.assertIn("Chemical storage board", body)
        self.assertIn("Present: 5", body)
        self.assertIn("SDS missing: 2", body)
        self.assertIn("removed: 1", body)
        self.assertIn("storage places: 3", body)
        for needle in (
            "Site A3262",
            "Site B3262",
            "Solvent3262",
            "Paint3262",
            "Powder3262",
            "Fuel3262",
            "Glue3262",
            "15 L",
            "3 kg",
            "40 L",
            "1910.1200",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Thinner3262", body.split("Removed")[0])

        rows = list(csv.reader(io.StringIO(self.get_ok("/chemical-board.csv"))))
        self.assertEqual(
            rows[0],
            [
                "site",
                "storage_place",
                "present",
                "sds_missing",
                "sds_missing_products",
                "quantity_total",
                "unit",
            ],
        )
        self.assertEqual(len(rows), 5)  # header + 4 place/unit rows
        flat = ["|".join(r) for r in rows]
        self.assertTrue(any("'=Store 1" in r and "|15|L" in r for r in flat), flat)
        self.assertTrue(any("'=Store 1" in r and "|3|kg" in r for r in flat), flat)
        self.assertTrue(any("Yard" in r and "|40|L" in r for r in flat), flat)
        self.assertTrue(any("Site B3262" in r and "Glue3262" in r for r in flat), flat)

        # Attach Paint's SDS on the chemicals screen: board moves.
        paint = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Paint3262'"
        )[0][0]
        status, _h, resp = self.c.post(
            f"/chemicals/{paint}/sds",
            {},
            files={"sds_file": ("paint3262-sds.pdf", SDS)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/chemical-board")
        self.assertIn("SDS missing: 1", body)

        # Remove Fuel on the chemicals screen: Yard leaves the board.
        fuel = self.sql("SELECT id FROM chemicals WHERE product_identifier='Fuel3262'")[
            0
        ][0]
        status, _h, resp = self.c.post(
            f"/chemicals/{fuel}/remove",
            {"removed_date": "2027-01-11", "reason": "Used up3262"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/chemical-board")
        self.assertIn("Present: 4", body)
        self.assertIn("removed: 2", body)
        self.assertIn("storage places: 2", body)
        self.assertNotIn("Fuel3262", body.split("Removed")[0])
