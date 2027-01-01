"""Chemical removal and restore stay named after restore.

Hand calculation before running (today 2027-01-11):
Solvent9100 20 L, Paint9100 40 L and Glue9100 6 kg are
present, so present = 3. Glue9100 removed 2027-01-08 with
reason "sent to other site9100" leaves present = 2.
Restoring it brings present back to 3, and the screen and
the CSV correction note must still name the removal date
and reason and the restore, so the restored chemical does
not read as never removed. Removing it again on
2027-01-11 with reason "container leaking9100" leaves
present = 2 with both removals named.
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


class ChemicalRemoveRestoreHistoryWd9100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Chem Site9100",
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
                "manufacturer": "Acme9100",
                "hazard_wording": "Flammable9100",
                "work_area": "Store A9100",
                "quantity": qty,
                "unit": unit,
                "sds_revision_date": "",
                "sds_accessible_at": "",
                "container_expiry_date": "",
            },
        )

    def present_count(self) -> int:
        conn = sqlite3.connect(self.db)
        count = conn.execute(
            "SELECT COUNT(*) FROM chemicals WHERE status='present'"
        ).fetchone()[0]
        conn.close()
        return int(count)

    def csv_note(self, name: str) -> str:
        rows = list(csv.DictReader(io.StringIO(self.get("/chemicals.csv"))))
        row = next(r for r in rows if r["product_identifier"] == name)
        return row["correction_note"]

    def test_removal_and_restore_stay_named(self) -> None:
        self.add("Solvent9100", "20", "L")
        self.add("Paint9100", "40", "L")
        self.add("Glue9100", "6", "kg")
        self.assertEqual(self.present_count(), 3)
        conn = sqlite3.connect(self.db)
        glue_id = conn.execute(
            "SELECT id FROM chemicals WHERE product_identifier='Glue9100'"
        ).fetchone()[0]
        conn.close()

        self.post(
            f"/chemicals/{glue_id}/remove",
            {"removed_date": "2027-01-08", "reason": "sent to other site9100"},
        )
        self.assertEqual(self.present_count(), 2)

        self.post(f"/chemicals/{glue_id}/restore", {})
        self.assertEqual(self.present_count(), 3)
        screen = self.get("/chemicals")
        self.assertIn("sent to other site9100", screen)
        self.assertIn("2027-01-08", screen)
        note = self.csv_note("Glue9100")
        self.assertIn("removed 2027-01-08", note)
        self.assertIn("sent to other site9100", note)
        self.assertIn("restored 2027-01-11", note)

        self.post(
            f"/chemicals/{glue_id}/remove",
            {"removed_date": "2027-01-11", "reason": "container leaking9100"},
        )
        self.assertEqual(self.present_count(), 2)
        note = self.csv_note("Glue9100")
        self.assertIn("sent to other site9100", note)
        self.assertIn("container leaking9100", note)


if __name__ == "__main__":
    unittest.main()
