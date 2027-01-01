"""A removed chemical standing at quantity zero re-imports from export.

Hand numbers first (today 2027-01-11, site opened 2026-12-01):
- Solvent2310 registered 20 L present, removed 2027-01-10, then
  corrected while removed 20 -> 0 L: that zero is the history of
  what left and stands removed.
- The inventory export therefore holds 1 row: quantity 0, unit L,
  status removed. Importing that exact export into a fresh
  database holding only the same site must import that 1 row,
  standing removed 0 L with present count 0, because the export
  promises re-import into an empty database.
- A present row at quantity 0 in the same exported header is
  still refused by line and imports 0 rows: zero present is
  none of it on site.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChemicalRemovedZeroReimportMain2310Tests(unittest.TestCase):
    def make_client(self) -> tuple[Client, str]:
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        client = Client(SitewardApp(db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = client.post(
            "/sites",
            {
                "name": "Chem Site2310",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        return client, db

    def counts(self, db: str) -> tuple[int, int, str]:
        conn = sqlite3.connect(db)
        present = conn.execute(
            "SELECT COUNT(*) FROM chemicals WHERE status='present'"
        ).fetchone()[0]
        removed = conn.execute(
            "SELECT COUNT(*) FROM chemicals WHERE status='removed'"
        ).fetchone()[0]
        row = conn.execute(
            "SELECT quantity FROM chemicals WHERE product_identifier='Solvent2310'"
        ).fetchone()
        conn.close()
        return int(present), int(removed), str(row[0]) if row else "absent"

    def test_removed_zero_export_reimports_present_zero_refused(self) -> None:
        client, db = self.make_client()
        fields = {
            "product_identifier": "Solvent2310",
            "manufacturer": "Acme2310",
            "hazard_wording": "Flammable2310",
            "work_area": "Store A2310",
            "quantity": "20",
            "unit": "L",
            "sds_revision_date": "2026-12-01",
            "sds_accessible_at": "Store office2310",
            "container_expiry_date": "",
        }
        status, _h, body = client.post("/chemicals", {"site_id": "1", **fields})
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        status, _h, body = client.post(
            "/chemicals/1/remove",
            {"removed_date": "2027-01-10", "reason": "used up2310"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        status, _h, body = client.post(
            "/chemicals/1/correct",
            {**fields, "quantity": "0", "reason": "emptied2310"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.counts(db), (0, 1, "0"))

        status, _h, exported = client.request("GET", "/chemicals.csv")
        self.assertTrue(status.startswith("200"), (status, exported[-300:]))
        self.assertIn(",0,L,", str(exported))
        self.assertIn(",removed,", str(exported))
        os.unlink(db)

        fresh, fresh_db = self.make_client()
        try:
            status, _h, body = fresh.post(
                "/chemicals/import",
                {"encoding": "utf-8"},
                files={"file": ("chemicals.csv", str(exported).encode())},
            )
            self.assertTrue(
                status.startswith(("200", "303")), (status, str(body)[-400:])
            )
            self.assertEqual(self.counts(fresh_db), (0, 1, "0"))

            present_zero = str(exported).replace(",removed,", ",present,")
            status, _h, body = fresh.post(
                "/chemicals/import",
                {"encoding": "utf-8"},
                files={"file": ("chemicals.csv", present_zero.encode())},
            )
            self.assertTrue(status.startswith("400"), (status, str(body)[-400:]))
            self.assertIn("0 imported", str(body))
            self.assertIn("quantity 0", str(body))
            self.assertEqual(self.counts(fresh_db), (0, 1, "0"))
        finally:
            os.unlink(fresh_db)


if __name__ == "__main__":
    unittest.main()
