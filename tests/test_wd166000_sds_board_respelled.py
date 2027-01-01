"""SDS access board counts a respelled access point once.

Hand calculation first (today 2027-01-11):
- Alpha166000, access "Office 166000": Solvent166000 SDS on file
  revised 2026-06-01, Paint166000 SDS missing.
- Same site, access respelled "office  166000": Powder166000 SDS on
  file revised 2025-01-15.
- Beta166000, access "Gate166000": Fuel166000 SDS missing.
Expected: access points entered 2, present 4, on file 2, missing 2,
share 50.00%. Office point present 3, on file 2, missing 1, share
66.67%, oldest entered revision 2025-01-15. CSV header + 2 rows,
present sum 4, "Office 166000" once.
Attaching Paint166000's SDS on the chemicals screen: missing 1,
on file 3, share 75.00%, access points still 2.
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

SDS = b"%PDF-1.4 fake sds bytes166000"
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


class SdsBoardRespelledWd166000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha166000", "Beta166000"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.add("1", "Solvent166000", "Office 166000", "2026-06-01", sds=True)
        self.add("1", "Paint166000", "Office 166000", "")
        self.add("1", "Powder166000", "office  166000", "2025-01-15", sds=True)
        self.add("2", "Fuel166000", "Gate166000", "")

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
                "manufacturer": "Acme166000",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store166000",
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

    def test_respelled_access_point_counted_once(self) -> None:
        body = self.get_ok("/sds-board")
        self.assertIn("Present: 4", body)
        self.assertIn("SDS on file: 2", body)
        self.assertIn("SDS missing: 2", body)
        self.assertIn("50.00%", body)
        self.assertIn("access points entered: 2", body)
        self.assertIn("(3 present, SDS on file: 2, SDS missing: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("oldest entered SDS revision: 2025-01-15", body)
        self.assertEqual(body.count("Office 166000"), 1)

        rows = list(csv.reader(io.StringIO(self.get_ok("/sds-board.csv"))))
        self.assertEqual(len(rows), 3)  # header + 2 access points
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 4)
        flat = [cell for row in rows for cell in row]
        self.assertEqual(flat.count("Office 166000"), 1)

        paint = self.chem_id("Paint166000")
        status, _h, resp = self.c.post(
            f"/chemicals/{paint}/sds",
            {"sds_revision_date": "2026-09-01"},
            files={"sds_file": ("paint166000-sds.pdf", SDS)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, resp[-300:]))
        body = self.get_ok("/sds-board")
        self.assertIn("access points entered: 2", body)
        self.assertIn("SDS missing: 1", body)
        self.assertIn("75.00%", body)
