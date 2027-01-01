"""Heat reading correction with recorded values refused (wd6900).

Hand calculation first (today 2027-07-11):
- Band B6900 at WBGT >= 28 C: 45 work / 15 rest.
- Reading H-6900 WBGT 27.0 + clothing adjustment 0 = effective
  27.0, below the lowest band; measured by "Dinaa6900".
  Readings 1, in a band 0, below lowest 1.
- Correct WBGT 27.0 -> 28.0, adjustment 0, measured by
  "Dina6900": effective 28.0, 45 work / 15 rest, in a band 1,
  below lowest 0, one history line.
- Resubmitting the recorded values (28.00 / 0.0 / Dina6900) is
  refused by name, no second history line, counts stand.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatReadingSameCorrectionWd6900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site6900",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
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

    def test_identical_correction_refused_history_stands(self) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": "B6900",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water6900",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-6900",
                "site_id": "1",
                "area": "Deck6900",
                "measured_at": "2027-07-11 11:00",
                "wbgt": "27.0",
                "unit": "C",
                "workload": "heavy6900",
                "clothing_adjustment": "0",
                "measured_by": "Dinaa6900",
                "notes": "",
            },
        )
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 1", body)
        self.assertIn("in a band: 0", body)
        self.assertIn("below the lowest band entered: 1", body)
        pk = self.sql("SELECT id FROM heat_readings WHERE reading_id='H-6900'")[0][0]

        self.post_ok(
            f"/heat/{pk}",
            {
                "form": "correct",
                "wbgt": "28.0",
                "clothing_adjustment": "0",
                "measured_by": "Dina6900",
                "reason": "Meter re-read6900",
                "actor": "Dina6900",
                "event_date": "2027-07-11",
            },
        )
        detail = self.get_ok(f"/heat/{pk}")
        self.assertIn("45 work / 15 rest", detail)
        self.assertIn("27.0 -&gt; 28.0", detail)
        body = self.get_ok("/heat")
        self.assertIn("in a band: 1", body)
        self.assertIn("below the lowest band entered: 0", body)

        status, _h, resp = self.c.post(
            f"/heat/{pk}",
            {
                "form": "correct",
                "wbgt": "28.00",
                "clothing_adjustment": "0.0",
                "measured_by": "Dina6900",
                "reason": "Meter re-read6900",
                "actor": "Dina6900",
                "event_date": "2027-07-11",
            },
        )
        self.assertFalse(status.startswith("303"), (status, resp[-400:]))
        self.assertIn("already stands", resp)
        detail = self.get_ok(f"/heat/{pk}")
        self.assertEqual(detail.count("27.0 -&gt; 28.0"), 1)
        self.assertNotIn("28.0 -&gt; 28", detail)
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 1", body)
        self.assertIn("in a band: 1", body)


if __name__ == "__main__":
    unittest.main()
