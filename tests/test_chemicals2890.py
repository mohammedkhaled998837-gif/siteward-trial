"""Chemical inventory + SDS file per substance (29 CFR 1910.1200).

Hand calculation first, site "Chem Site2890":
- Import 3 rows (Solvent2890, Paint2890, Glue2890), no SDS files:
  present 3, SDS on file 0, SDS missing 3.
- Add Resin2890 on screen with its SDS file: present 4, on file 1,
  missing 3. Adding Solvent2890 again at the same site is refused by
  name and changes nothing.
- Attach the SDS file to Paint2890: on file 2, missing 2.
- Remove Glue2890 with date+reason: present 3, missing 1.
  Restore it: present 4, missing 2.
- Bad import (blank product line 2, duplicate Resin2890 line 3, bad
  quantity line 4): all three errors named by line, 0 imported.
- Export: header + 4 rows; sds_on_file yes Paint/Resin, no
  Solvent/Glue. The SDS download returns the attached bytes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "site,product_identifier,manufacturer,hazard_wording,work_area,"
    "quantity,unit,sds_revision_date,sds_accessible_at\n"
)
IMPORT3 = HEADER + (
    "Chem Site2890,Solvent2890,Acme2890,Flammable liquid,Store A,20,L,"
    "2025-03-01,Site office shelf\n"
    "Chem Site2890,Paint2890,Acme2890,May cause drowsiness,Store A,40,L,"
    "2025-05-02,Site office shelf\n"
    "Chem Site2890,Glue2890,Bond2890,Causes skin irritation,Store B,6,kg,"
    "2024-11-20,Store B cabinet\n"
)
BAD = HEADER + (
    "Chem Site2890,,Acme2890,Flammable,Store A,1,L,2025-01-01,Office\n"
    "Chem Site2890,Resin2890,Acme2890,Flammable,Store A,1,L,2025-01-01,Office\n"
    "Chem Site2890,New2890,Acme2890,Flammable,Store A,many,L,2025-01-01,Office\n"
)
SDS = b"%PDF-1.4 fake sds bytes2890"


class Chemicals2890Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Site2890",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def counts(self):
        return self.sql(
            "SELECT COUNT(*), SUM(sds_data IS NOT NULL),"
            " SUM(sds_data IS NULL) FROM chemicals WHERE status='present'"
        )[0]

    def test_inventory_sds_gap_import_export(self):
        status, _h, body = self.c.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("chemicals2890.csv", IMPORT3.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.counts(), (3, 0, 3))

        status, _h, body = self.c.request("GET", "/chemicals")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("SDS missing: 3", body)
        self.assertIn("1910.1200", body)

        # Add one with its SDS file attached.
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Resin2890",
                "manufacturer": "Acme2890",
                "hazard_wording": "Flammable liquid and vapour",
                "work_area": "Store A",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "2026-01-15",
                "sds_accessible_at": "Site office shelf",
            },
            files={"sds_file": ("resin2890-sds.pdf", SDS)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.counts(), (4, 1, 3))

        # Same product identifier present at the same site: refused.
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "solvent2890",
                "manufacturer": "Other2890",
                "hazard_wording": "Flammable",
                "work_area": "Store C",
                "quantity": "1",
                "unit": "L",
                "sds_revision_date": "",
                "sds_accessible_at": "",
            },
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("Solvent2890", body)
        self.assertEqual(self.counts(), (4, 1, 3))

        # Attach SDS to Paint2890; download returns the same bytes.
        paint_id = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Paint2890'"
        )[0][0]
        status, _h, body = self.c.post(
            f"/chemicals/{paint_id}/sds",
            {"sds_revision_date": "2025-05-02"},
            files={"sds_file": ("paint2890-sds.pdf", SDS)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.counts(), (4, 2, 2))
        status, headers, payload = self.c.request("GET", f"/chemicals/{paint_id}/sds")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("paint2890-sds.pdf", headers.get("Content-Disposition", ""))
        self.assertIn("fake sds bytes2890", payload)

        # Remove Glue2890 with reason, then restore it.
        glue_id = self.sql(
            "SELECT id FROM chemicals WHERE product_identifier='Glue2890'"
        )[0][0]
        status, _h, body = self.c.post(
            f"/chemicals/{glue_id}/remove",
            {"removed_date": "2027-01-09", "reason": "Used up2890"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.counts(), (3, 2, 1))
        status, _h, body = self.c.post(f"/chemicals/{glue_id}/restore", {})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.counts(), (4, 2, 2))

        # Bad file: every error by line, 0 imported.
        status, _h, body = self.c.post(
            "/chemicals/import",
            {"encoding": "utf-8"},
            files={"file": ("bad2890.csv", BAD.encode())},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        for needle in ("Line 2", "Line 3", "Line 4", "0 imported"):
            self.assertIn(needle, body)
        self.assertEqual(self.counts(), (4, 2, 2))

        # Export carries the hand-calculated rows and SDS flags.
        status, _h, body = self.c.request("GET", "/chemicals.csv")
        self.assertTrue(status.startswith("200"), status)
        lines = [ln for ln in body.strip().splitlines() if ln]
        self.assertEqual(len(lines), 5)
        self.assertIn("sds_on_file", lines[0])
        by_product = {ln.split(",")[1]: ln for ln in lines[1:]}
        self.assertIn(",yes,", by_product["Paint2890"])
        self.assertIn(",yes,", by_product["Resin2890"])
        self.assertIn(",no,", by_product["Solvent2890"])
        self.assertIn(",no,", by_product["Glue2890"])


if __name__ == "__main__":
    unittest.main()
