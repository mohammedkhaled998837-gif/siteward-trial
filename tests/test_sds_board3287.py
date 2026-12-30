"""SDS access board: present chemicals by SDS access point.

Hand calculation first:
- Site A, access point "=Site office3287": Solvent3287 SDS on file
  revised 2026-06-01, Paint3287 SDS missing, Powder3287 SDS on file
  revised 2025-01-15. Present 3, on file 2, missing 1 (Paint3287
  named), share 2/3 = 66.67%, oldest entered revision 2025-01-15.
- Site A, no access point entered: Glue3287 SDS on file, no revision
  entered. Present 1, on file 1, share 100.00%, and the missing
  access point is named as a gap, never counted as accessible.
- Site B, access point "Gate cabin3287": Fuel3287 SDS missing.
  Present 1, on file 0, share 0.00%.
- Removed: Thinner3287 with SDS at the office point. Removed 1, in
  no access point and no share.
Board totals: present 5, on file 3, missing 2, share 3/5 = 60.00%,
access points entered 2, access point not entered 1, removed 1.
CSV: header + 3 rows (office, not-entered, gate cabin), the
formula-leading access point escaped.
Attaching Paint3287's SDS on the chemicals screen: missing 2 -> 1,
share 60.00% -> 80.00%. Correcting Glue3287's access point to the
office on the chemicals screen: not-entered 1 -> 0 and the office
point holds 4 present. No SDS expiry or review interval is claimed:
1910.1200(g)(1)/(g)(8) require the SDS in the workplace, readily
accessible during each shift; they set no revision age limit here.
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

SDS = b"%PDF-1.4 fake sds bytes3287"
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
OFFICE = "=Site office3287"


class SdsBoard3287Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Site A3287", "Site B3287"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.add("1", "Solvent3287", OFFICE, "2026-06-01", sds=True)
        self.add("1", "Paint3287", OFFICE, "")
        self.add("1", "Powder3287", OFFICE, "2025-01-15", sds=True)
        self.add("1", "Glue3287", "", "", sds=True)
        self.add("2", "Fuel3287", "Gate cabin3287", "")
        self.add("1", "Thinner3287", OFFICE, "2026-06-01", sds=True)
        thinner = self.chem_id("Thinner3287")
        status, _h, body = self.c.post(
            f"/chemicals/{thinner}/remove",
            {"removed_date": "2027-01-10", "reason": "Returned3287"},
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

    def add(
        self, site: str, product: str, access: str, revision: str, sds: bool = False
    ) -> None:
        files = {"sds_file": (f"{product}-sds.pdf", SDS)} if sds else None
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": site,
                "product_identifier": product,
                "manufacturer": "Acme3287",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store3287",
                "quantity": "1",
                "unit": "L",
                "sds_revision_date": revision,
                "sds_accessible_at": access,
            },
            files=files,
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_points_share_csv_and_screen_moves(self) -> None:
        body = self.get_ok("/sds-board")
        self.assertIn("SDS access board", body)
        self.assertIn("Present: 5", body)
        self.assertIn("SDS on file: 3", body)
        self.assertIn("SDS missing: 2", body)
        self.assertIn("60.00%", body)
        self.assertIn("access points entered: 2", body)
        self.assertIn("access point not entered: 1", body)
        self.assertIn("removed: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("oldest entered SDS revision: 2025-01-15", body)
        self.assertIn("Paint3287", body)
        self.assertIn("Glue3287", body)
        self.assertIn("0.00%", body)
        self.assertNotIn("Thinner3287", body)

        rows = list(csv.reader(io.StringIO(self.get_ok("/sds-board.csv"))))
        self.assertEqual(len(rows), 4)  # header + 3 access points
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Site office3287", flat)

        paint = self.chem_id("Paint3287")
        status, _h, resp = self.c.post(
            f"/chemicals/{paint}/sds",
            {"sds_revision_date": "2026-09-01"},
            files={"sds_file": ("paint3287-sds.pdf", SDS)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/sds-board")
        self.assertIn("SDS missing: 1", body)
        self.assertIn("80.00%", body)

        glue = self.chem_id("Glue3287")
        status, _h, resp = self.c.post(
            f"/chemicals/{glue}/correct",
            {
                "product_identifier": "Glue3287",
                "manufacturer": "Acme3287",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store3287",
                "quantity": "1",
                "unit": "L",
                "sds_accessible_at": OFFICE,
                "reason": "SDS moved to office3287",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/sds-board")
        self.assertIn("access point not entered: 0", body)
        self.assertIn("(4 present", body)

    def test_empty_board_share_undefined(self) -> None:
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            client = Client(SitewardApp(db, today_fn=lambda: date(2027, 1, 11)))
            status, _h, body = client.request("GET", "/sds-board")
            self.assertTrue(status.startswith("200"), (status, body[-300:]))
            self.assertIn("Present: 0", body)
            self.assertIn("undefined", body)
        finally:
            os.unlink(db)
