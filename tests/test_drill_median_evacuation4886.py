"""Median evacuation time of the live drills, beside the counts.

Hand calculation first (today 2027-01-11):
- Live drills measured 300, 180 and 240 seconds; sorted
  180/240/300, so the median evacuation time is 240 seconds on
  the list screen and in every register CSV row.
- A withdrawn drill measured 60 seconds is outside the median:
  counting it would give (180 + 240) / 2 = 210, not 240.
- Adding a fourth live drill at 420 seconds makes the times
  180/240/300/420, so the even median is (240 + 300) / 2 = 270.
- With no live drill the median is undefined, never 0, and the
  CSV cell is blank. No evacuation-time target is set against
  it: 1926.35 sets none.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from typing import Any

from siteward.pages.drills_csv import median_evacuation_seconds
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillMedianEvacuation4886Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Median Site4886",
                "street_address": "4 Alarm Way",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def create_drill(self, drill_id: str, seconds: str, day: str) -> int:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": "1",
                "drill_date": day,
                "kind": "fire",
                "conducted_by": "Mona4886",
                "scenario": "Workshop fire",
                "assembly_point": "Gate B",
                "evacuation_seconds": seconds,
                "expected_headcount": "10",
                "accounted_headcount": "10",
                "cadence_days": "90",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,))[
                0
            ][0]
        )

    def csv_medians(self) -> list[str]:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/drills.csv"))))
        return [row["median_evacuation_seconds"] for row in rows]

    def test_median_live_drills_screen_and_csv(self) -> None:
        # No live drill yet: undefined on screen, header only in CSV.
        body = self.get_ok("/drills")
        self.assertIn("median evacuation: undefined", body)
        self.assertEqual(self.csv_medians(), [])
        self.create_drill("DR-A4886", "300", "2027-01-04")
        self.create_drill("DR-B4886", "180", "2027-01-05")
        self.create_drill("DR-C4886", "240", "2027-01-06")
        withdrawn = self.create_drill("DR-D4886", "60", "2027-01-07")
        self.post_ok(
            f"/drills/{withdrawn}",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Mona4886",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/drills")
        self.assertIn("median evacuation: 240 seconds", body)
        self.assertEqual(self.csv_medians(), ["240"] * 4)
        # Even count: (240 + 300) / 2 = 270 everywhere.
        self.create_drill("DR-E4886", "420", "2027-01-08")
        body = self.get_ok("/drills")
        self.assertIn("median evacuation: 270 seconds", body)
        self.assertEqual(self.csv_medians(), ["270"] * 5)

    def test_median_helper_undefined_and_even(self) -> None:
        self.assertIsNone(median_evacuation_seconds([]))
        self.assertEqual(median_evacuation_seconds([0]), Decimal(0))
        self.assertEqual(median_evacuation_seconds([300, 180, 240, 420]), Decimal(270))


if __name__ == "__main__":
    unittest.main()
