"""Container label board: present chemicals by work area.

Hand calculation first (workplace label = product identifier plus
words giving at least general hazard information,
1910.1200(f)(6)(ii); the register holds the identifier and the
hazard wording as entered, and the board reads entered wording
only — it cannot see the physical container):
- Site A, work area "=Store3320": Solvent3320 wording entered,
  Paint3320 wording missing, Powder3320 wording entered.
  Present 3, entered 2, missing 1 (Paint3320 named),
  share 2/3 = 66.67%.
- Site A, work area "Yard3320": Glue3320 wording missing.
  Present 1, entered 0, missing 1, share 0.00%.
- Site B, work area "Store3320": Fuel3320 wording entered.
  Present 1, entered 1, share 100.00%.
- Removed: Thinner3320 with wording entered. Removed 1, in no
  work area and no share.
Board totals: present 5, hazard wording entered 3, missing 2,
share 3/5 = 60.00%, work areas 3, removed 1.
CSV: header + 3 rows (one per work area), the formula-leading
work area escaped.
Correcting Paint3320's hazard wording on the chemicals screen:
missing 2 -> 1, share 60.00% -> 80.00%.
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
STORE = "=Store3320"


class LabelBoard3320Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Site A3320", "Site B3320"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.add("1", "Solvent3320", STORE, "Flammable liquid")
        self.add("1", "Paint3320", STORE, "")
        self.add("1", "Powder3320", STORE, "May cause respiratory irritation")
        self.add("1", "Glue3320", "Yard3320", "")
        self.add("2", "Fuel3320", "Store3320", "Flammable liquid")
        self.add("1", "Thinner3320", STORE, "Flammable liquid")
        thinner = self.chem_id("Thinner3320")
        status, _h, body = self.c.post(
            f"/chemicals/{thinner}/remove",
            {"removed_date": "2027-01-10", "reason": "Returned3320"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def chem_id(self, product: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM chemicals WHERE product_identifier=?", (product,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def add(self, site: str, product: str, area: str, wording: str) -> None:
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": site,
                "product_identifier": product,
                "manufacturer": "Acme3320",
                "hazard_wording": wording,
                "work_area": area,
                "quantity": "1",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_areas_share_csv_and_screen_moves(self) -> None:
        body = self.get_ok("/label-board")
        self.assertIn("Container label board", body)
        self.assertIn("Present: 5", body)
        self.assertIn("hazard wording entered: 3", body)
        self.assertIn("hazard wording missing: 2", body)
        self.assertIn("60.00%", body)
        self.assertIn("work areas: 3", body)
        self.assertIn("removed: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("Paint3320", body)
        self.assertIn("Glue3320", body)
        self.assertIn("0.00%", body)
        self.assertIn("100.00%", body)
        self.assertNotIn("Thinner3320", body)

        rows = list(csv.reader(io.StringIO(self.get_ok("/label-board.csv"))))
        self.assertEqual(len(rows), 4)  # header + 3 work areas
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Store3320", flat)

        paint = self.chem_id("Paint3320")
        status, _h, resp = self.c.post(
            f"/chemicals/{paint}/correct",
            {
                "product_identifier": "Paint3320",
                "manufacturer": "Acme3320",
                "hazard_wording": "May cause drowsiness",
                "work_area": STORE,
                "quantity": "1",
                "unit": "L",
                "sds_accessible_at": "",
                "reason": "Label wording copied3320",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/label-board")
        self.assertIn("hazard wording missing: 1", body)
        self.assertIn("80.00%", body)

    def test_empty_board_share_undefined(self) -> None:
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            client = Client(SitewardApp(db, today_fn=lambda: date(2027, 1, 11)))
            status, _h, body = client.request("GET", "/label-board")
            self.assertTrue(status.startswith("200"), (status, body[-300:]))
            self.assertIn("Present: 0", body)
            self.assertIn("undefined", body)
        finally:
            os.unlink(db)
