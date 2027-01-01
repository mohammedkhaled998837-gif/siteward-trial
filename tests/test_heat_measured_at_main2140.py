"""Mistyped heat reading measured_at is correctable on its screen.

Hand calculation first (today 2027-07-11, site opened 2026-12-01):
- Band B2140S2: WBGT >= 28 C -> 45 work / 15 rest.
- H-2140S2 measured typed 2027-07-11 11:00, really 10:00; WBGT
  29.5 + clothing adjustment 0.5 = effective 30.0, in band, 45/15.
- Correcting measured_at only to 2027-07-11 10:00 stands, old ->
  new named, effective still 30.0. Blank, future 2027-07-12 10:00,
  before-opening 2026-11-30 10:00 and an identical resubmit are
  refused, nothing saved.
- H-2140S2B identical in every other field at 09:00 stands;
  correcting H-2140S2 onto 09:00 is refused naming H-2140S2B.
- A correction without measured_at keeps the recorded moment.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatMeasuredAtMain2140Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2140S2",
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
                "band_id": "B2140S2",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water2140S2",
            },
        )
        self.add_reading("H-2140S2", "2027-07-11 11:00")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add_reading(self, reading_id: str, measured_at: str) -> None:
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": "1",
                "area": "Deck2140S2",
                "measured_at": measured_at,
                "wbgt": "29.5",
                "unit": "C",
                "workload": "heavy2140S2",
                "clothing_adjustment": "0.5",
                "measured_by": "Dina2140S2",
                "notes": "",
            },
        )

    def row(self, reading_id: str = "H-2140S2") -> Any:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT measured_at, measured_by FROM heat_readings WHERE reading_id=?",
            (reading_id,),
        ).fetchone()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "wbgt": "29.5",
            "clothing_adjustment": "0.5",
            "measured_by": "Dina2140S2",
            "measured_at": "2027-07-11 10:00",
            "reason": "meter log2140S2 shows 10:00",
            "actor": "Lead2140S2",
            "event_date": "2027-07-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/heat/1", fields)
        return str(status), str(body)

    def test_measured_at_corrected_controls_refused(self) -> None:
        status, body = self.correct()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.row(), ("2027-07-11 10:00", "Dina2140S2"))

        detail = self.get_ok("/heat/1")
        self.assertIn("measured 2027-07-11 10:00", detail)
        self.assertIn("measured_at 2027-07-11 11:00 -&gt; 2027-07-11 10:00", detail)
        self.assertIn("effective WBGT 30.0", detail)
        self.assertIn("45 work / 15 rest", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/heat.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["measured_at"], "2027-07-11 10:00")
        self.assertEqual(rows[0]["effective_wbgt"], "30.0")

        for over, needle in (
            ({"measured_at": ""}, "measured_at is empty"),
            ({"measured_at": "2027-07-12 10:00"}, "2027-07-12"),
            ({"measured_at": "2026-11-30 10:00"}, "Alpha2140S2"),
            ({}, "nothing"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
            self.assertEqual(self.row()[0], "2027-07-11 10:00")

        self.add_reading("H-2140S2B", "2027-07-11 09:00")
        status, body = self.correct(measured_at="2027-07-11 09:00")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("H-2140S2B", body)
        self.assertEqual(self.row()[0], "2027-07-11 10:00")

        fields = {
            "form": "correct",
            "wbgt": "29.5",
            "clothing_adjustment": "0.5",
            "measured_by": "D.2140S2",
            "reason": "spelling checked2140S2",
            "actor": "Lead2140S2",
            "event_date": "2027-07-11",
        }
        status, _h, _body = self.c.post("/heat/1", fields)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("2027-07-11 10:00", "D.2140S2"))


if __name__ == "__main__":
    unittest.main()
