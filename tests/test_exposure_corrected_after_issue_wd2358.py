"""Exposure reading corrected after the month CSV was issued.

Hand calculation first (today 2027-02-03):
- EX-2358 silica measured 2027-01-06: 62 against entered limit 50
  -> 124.00% of limit, over. The January CSV issued then carries
  62 / 124.00 / over limit.
- Lab correction 2027-02-03: measured 62 -> 45, limit stays 50
  -> 90.00% of limit, under. Difference -17.
- The issued copy stays byte for byte. Current list, detail and
  CSV name current 45 / 90.00% / under and the correction
  62 -> 45 with reason and date, never a silent rewrite.
  Counts: live 1, over 0, under 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExposureCorrectedAfterIssueWd2358Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 3)))
        self.post_ok(
            "/sites",
            {
                "name": "Exposure Site2358",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_correction_named_current_issued_copy_frozen(self) -> None:
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-2358",
                "site_id": "1",
                "agent": "Respirable crystalline silica",
                "task_area": "Cutting bay2358",
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab2358",
                "worker_or_area": "Saw operator2358",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        issued_csv = self.get_ok("/exposure.csv")
        self.assertIn("EX-2358", issued_csv)
        self.assertIn(",62,", issued_csv)
        self.assertIn("124.00", issued_csv)
        self.assertIn("over limit", issued_csv)
        pk = int(self.sql("SELECT id FROM exposure_samples")[0][0])

        self.post_ok(
            f"/exposure/{pk}",
            {
                "form": "correct",
                "measured_value": "45",
                "limit_value": "50",
                "reason": "Lab reweigh2358",
                "actor": "Dina2358",
                "event_date": "2027-02-03",
            },
        )

        # Issued copy is the captured bytes, unchanged.
        self.assertIn(",62,", issued_csv)
        self.assertNotIn("45", issued_csv)
        self.assertNotIn("Lab reweigh2358", issued_csv)

        detail = self.get_ok(f"/exposure/{pk}")
        self.assertIn("Measured 45", detail)
        self.assertIn("90.00% of limit, under limit", detail)
        self.assertIn("62 -&gt; 45", detail)
        self.assertIn("Lab reweigh2358", detail)

        listing = self.get_ok("/exposure")
        self.assertIn("Live samples: 1", listing)
        self.assertIn("over limit: 0", listing)
        self.assertIn("under limit: 1", listing)
        self.assertIn("45 ug/m3 of 50 ug/m3", listing)
        self.assertIn("90.00% of limit", listing)
        self.assertIn("62 -&gt; 45", listing)
        self.assertIn("Lab reweigh2358", listing)
        self.assertIn("2027-02-03", listing)

        current_csv = self.get_ok("/exposure.csv")
        self.assertIn(",45,", current_csv)
        self.assertIn("90.00", current_csv)
        self.assertIn("under limit", current_csv)
        self.assertIn("62 -> 45", current_csv)
        self.assertIn("Lab reweigh2358", current_csv)
        self.assertIn("2027-02-03", current_csv)


if __name__ == "__main__":
    unittest.main()
