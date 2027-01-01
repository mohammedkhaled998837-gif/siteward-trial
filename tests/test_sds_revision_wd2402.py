"""SDS revision replaces the older sheet (QUEUE job25).

Hand calculation first (today 2027-01-11):
- Solvent2402 present with SDS rev 2025-03-01
  (solvent2402-2025.pdf): present 1, on file 1, missing 0.
- Revised SDS rev 2026-06-15 (solvent2402-2026.pdf) replaces it:
  current revision named 2026-06-15, download returns the new
  bytes, counts still 1/1/0, and the old revision date and
  filename stay in the audit history.
- Re-uploading the old sheet (rev 2025-03-01) is refused by
  name; nothing stored, current stays 2026-06-15.
- Replacing with a blank revision date while one is recorded
  is refused by name; nothing stored.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

OLD = b"%PDF-1.4 old sds 2025 wd2402"
NEW = b"%PDF-1.4 new sds 2026 wd2402"


class SdsRevisionWd2402Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Chem Site2402",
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
        status, _h, body = self.c.post(
            "/chemicals",
            {
                "site_id": "1",
                "product_identifier": "Solvent2402",
                "manufacturer": "Acme2402",
                "hazard_wording": "Flammable liquid",
                "work_area": "Store A",
                "quantity": "20",
                "unit": "L",
                "sds_revision_date": "2025-03-01",
                "sds_accessible_at": "Site office shelf",
            },
            files={"sds_file": ("solvent2402-2025.pdf", OLD)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def test_revision_replaces_older_and_old_upload_refused(self) -> None:
        status, _h, body = self.c.request("GET", "/chemicals")
        self.assertIn("revised 2025-03-01", body)

        # Supplier's revised sheet replaces the older one.
        status, _h, body = self.c.post(
            "/chemicals/1/sds",
            {"sds_revision_date": "2026-06-15"},
            files={"sds_file": ("solvent2402-2026.pdf", NEW)},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        status, _h, body = self.c.request("GET", "/chemicals")
        self.assertIn("revised 2026-06-15", body)
        self.assertIn("SDS missing: 0", body)
        status, headers, payload = self.c.request("GET", "/chemicals/1/sds")
        self.assertIn("solvent2402-2026.pdf", headers.get("Content-Disposition", ""))
        self.assertIn("new sds 2026", payload)
        # Old revision preserved in audit history.
        details = " ".join(
            str(r[0])
            for r in self.sql("SELECT detail FROM audit_log WHERE entity='chemical'")
        )
        self.assertIn("2025-03-01", details)
        self.assertIn("solvent2402-2025.pdf", details)

        # Old sheet uploaded again by mistake: refused by name.
        status, _h, body = self.c.post(
            "/chemicals/1/sds",
            {"sds_revision_date": "2025-03-01"},
            files={"sds_file": ("solvent2402-2025.pdf", OLD)},
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("2026-06-15", body)
        # Blank revision date while one is recorded: refused.
        status, _h, body = self.c.post(
            "/chemicals/1/sds",
            {"sds_revision_date": ""},
            files={"sds_file": ("mystery2402.pdf", OLD)},
        )
        self.assertTrue(status.startswith("400"), (status, body[-300:]))
        self.assertIn("2026-06-15", body)

        # Nothing stored by either refusal.
        status, _h, body = self.c.request("GET", "/chemicals")
        self.assertIn("revised 2026-06-15", body)
        status, _h, payload = self.c.request("GET", "/chemicals/1/sds")
        self.assertIn("new sds 2026", payload)


if __name__ == "__main__":
    unittest.main()
