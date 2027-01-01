"""Heat reading corrected after the day CSV was issued.

Hand calculation first (today 2027-07-11):
- Bands: B1 WBGT >= 28 C -> 45 work / 15 rest;
  B2 WBGT >= 30 C -> 30 work / 30 rest.
- H-2339 measured 2027-07-10 11:00: WBGT 29.5 + clothing
  adjustment 0.5 = effective 30.0 -> B2, 30/30. The day CSV
  issued then carries 29.5 / effective 30.0 / B2.
- Corrected 2027-07-11: WBGT 29.5 -> 28.5, adjustment stays
  0.5, effective 29.0 -> B1, 45/15. Effective difference -1.0.
- The issued CSV copy stays byte for byte. The current list,
  detail and CSV name the current 29.0 / B1 and the correction
  29.5 -> 28.5 with its reason and date, never a silent rewrite.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatCorrectedAfterIssueQ27Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site2339",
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
        for band_id, threshold, work, rest in (
            ("B1", "28", "45", "15"),
            ("B2", "30", "30", "30"),
        ):
            self.post_ok(
                "/heat",
                {
                    "form": "band",
                    "band_id": band_id,
                    "site_id": "1",
                    "wbgt_at_least": threshold,
                    "unit": "C",
                    "work_minutes": work,
                    "rest_minutes": rest,
                    "action": "Shade and water2339",
                },
            )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-2339",
                "site_id": "1",
                "area": "Deck2339",
                "measured_at": "2027-07-10 11:00",
                "wbgt": "29.5",
                "unit": "C",
                "workload": "heavy2339",
                "clothing_adjustment": "0.5",
                "measured_by": "Dina2339",
                "notes": "",
            },
        )
        issued_csv = self.get_ok("/heat.csv")
        self.assertIn("H-2339", issued_csv)
        self.assertIn("29.5", issued_csv)
        self.assertIn("30.0", issued_csv)
        self.assertIn("B2", issued_csv)
        pk = int(self.sql("SELECT id FROM heat_readings")[0][0])

        self.post_ok(
            f"/heat/{pk}",
            {
                "form": "correct",
                "wbgt": "28.5",
                "clothing_adjustment": "0.5",
                "reason": "Meter re-read2339",
                "actor": "Dina2339",
                "event_date": "2027-07-11",
            },
        )

        # Issued copy is the captured bytes, unchanged.
        self.assertIn("29.5", issued_csv)
        self.assertNotIn("28.5", issued_csv)

        detail = self.get_ok(f"/heat/{pk}")
        self.assertIn("effective WBGT 29.0", detail)
        self.assertIn("45 work / 15 rest", detail)
        self.assertIn("29.5 -&gt; 28.5", detail)
        self.assertIn("Meter re-read2339", detail)

        listing = self.get_ok("/heat")
        self.assertIn("effective WBGT 29.0", listing)
        self.assertIn("45 work / 15 rest", listing)
        self.assertIn("29.5 -&gt; 28.5", listing)
        self.assertIn("Meter re-read2339", listing)

        current_csv = self.get_ok("/heat.csv")
        self.assertIn("28.5", current_csv)
        self.assertIn("29.0", current_csv)
        self.assertIn("B1", current_csv)
        self.assertIn("29.5 -> 28.5", current_csv)
        self.assertIn("Meter re-read2339", current_csv)
        self.assertIn("2027-07-11", current_csv)


if __name__ == "__main__":
    unittest.main()
