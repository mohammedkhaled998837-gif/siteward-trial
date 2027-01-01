"""Older SDS sheet refused over a recorded revision, no file yet.

Hand calculation first (today 2027-01-11): site Alpha1009P18
opened 2026-12-01. Paint1009P18, 10 L in Store A1009P18, SDS
revision recorded 2026-12-05, no file attached: present 1, SDS
on file 0, SDS missing 1.
- Attaching the old sheet revised 2026-02-05 is refused naming
  2026-02-05 and the recorded 2026-12-05; counts stay 1/0/1 and
  the recorded revision stands.
- Attaching a file with a blank revision date is refused naming
  the recorded 2026-12-05; counts stay 1/0/1.
- Control: attaching the sheet revised 2026-12-05 itself stands:
  present 1, on file 1, missing 0, download returns its bytes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

OLD = b"%PDF-1.4 old sds 2026-02-05 watchdog1009p18"
CURRENT = b"%PDF-1.4 current sds 2026-12-05 watchdog1009p18"


class ChemicalSdsOlderNoFileWatchdog1009p18Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1009P18",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Paint1009P18",
                "manufacturer": "Acme1009P18",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A1009P18",
                "quantity": "10",
                "unit": "L",
                "sds_revision_date": "2026-12-05",
                "sds_accessible_at": "Store office1009P18",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def counts(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT COUNT(*), "
            "SUM(CASE WHEN sds_data IS NOT NULL THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN sds_data IS NULL THEN 1 ELSE 0 END) "
            "FROM chemicals WHERE status='present'"
        )[0]

    def test_older_or_undated_sheet_refused_recorded_revision_stands(self) -> None:
        self.assertEqual(self.counts(), (1, 0, 1))

        # The old sheet from the drawer: refused, nothing stored.
        status, _h, body = self.c.post(
            "/chemicals/1/sds",
            {"sds_revision_date": "2026-02-05"},
            files={"sds_file": ("paint1009p18-old.pdf", OLD)},
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("2026-02-05", body)
        self.assertIn("2026-12-05", body)
        self.assertEqual(self.counts(), (1, 0, 1))
        self.assertEqual(
            self.sql("SELECT sds_revision_date FROM chemicals"),
            [("2026-12-05",)],
        )

        # An undated file cannot be told to be the recorded sheet.
        status, _h, body = self.c.post(
            "/chemicals/1/sds",
            {"sds_revision_date": ""},
            files={"sds_file": ("paint1009p18-mystery.pdf", OLD)},
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("2026-12-05", body)
        self.assertEqual(self.counts(), (1, 0, 1))

        # Control: the recorded revision itself attaches.
        status, _h, body = self.c.post(
            "/chemicals/1/sds",
            {"sds_revision_date": "2026-12-05"},
            files={"sds_file": ("paint1009p18-current.pdf", CURRENT)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.counts(), (1, 1, 0))
        status, _h, payload = self.c.request("GET", "/chemicals/1/sds")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("current sds 2026-12-05", payload)


if __name__ == "__main__":
    unittest.main()
