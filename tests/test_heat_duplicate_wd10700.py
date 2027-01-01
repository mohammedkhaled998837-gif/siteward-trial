"""Identical live heat reading under a new id is refused (wd10700).

Hand calculation first (today 2027-07-11):
- Band B10700 site 1 unit C, WBGT >= 28 -> 45 work / 15 rest.
- Reading H-10700 WBGT 29.5 + clothing adjustment 0.5 =
  effective 30.0: heat readings 1, in a band 1, below 0.
- The identical reading resubmitted as H-10700B (wbgt written
  29.50) must be refused naming H-10700; counts stay 1/1/0.
- A different reading, WBGT 27.0 + 0.5 = 27.5, below the band:
  readings 2, in a band 1, below 1.
- After H-10700 is withdrawn, the identical reading recorded
  again as H-10700B stands: readings 2, in a band 1, below 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatDuplicateWd10700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site10700",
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
        self.post_ok(
            "/heat",
            {
                "form": "band",
                "band_id": "B10700",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water10700",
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

    def fields(self, **over: str) -> dict[str, str]:
        values = {
            "form": "reading",
            "reading_id": "H-10700",
            "site_id": "1",
            "area": "Deck10700",
            "measured_at": "2027-07-11 11:00",
            "wbgt": "29.5",
            "unit": "C",
            "workload": "heavy10700",
            "clothing_adjustment": "0.5",
            "measured_by": "Dina10700",
            "notes": "",
        }
        values.update(over)
        return values

    def test_identical_live_reading_refused_counts_stand(self) -> None:
        self.post_ok("/heat", self.fields())
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 1", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("below the lowest band entered: 0", body)

        status, _h, refused = self.c.post(
            "/heat", self.fields(reading_id="H-10700B", wbgt="29.50")
        )
        self.assertFalse(status.startswith("303"), (status, refused[-400:]))
        self.assertIn("already recorded as H-10700", refused)
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 1", body)
        self.assertIn("in a band: 1", body)

        self.post_ok(
            "/heat",
            self.fields(
                reading_id="H-10700C",
                measured_at="2027-07-11 12:00",
                wbgt="27.0",
            ),
        )
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 2", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("below the lowest band entered: 1", body)

        pk = self.sql("SELECT id FROM heat_readings WHERE reading_id='H-10700'")[0][0]
        self.post_ok(
            f"/heat/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice10700",
                "actor": "Mona10700",
                "event_date": "2027-07-11",
            },
        )
        self.post_ok("/heat", self.fields(reading_id="H-10700B"))
        body = self.get_ok("/heat")
        self.assertIn("Heat readings: 2", body)
        self.assertIn("in a band: 1", body)
        self.assertIn("below the lowest band entered: 1", body)


if __name__ == "__main__":
    unittest.main()
