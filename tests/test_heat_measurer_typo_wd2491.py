"""Heat reading measurer name typo.

Hand calculation first (today 2027-07-11):
- Band B2491: WBGT >= 28 C -> 45 work / 15 rest.
- H-2491 measured 2027-07-11 11:00: WBGT 29.5 + clothing
  adjustment 0.5 = effective 30.0 -> B2491, 45/15.
- Measurer recorded "Dnia2491"; who measured is "Dina2491".
- Correcting only the spelling with a written reason (same
  WBGT 29.5 and adjustment 0.5 resubmitted) must keep the
  effective 30.0 and the 45/15 schedule standing, name the old
  spelling and reason on the reading page, and the CSV must
  carry measured_by Dina2491 with effective 30.0.
- Blank measurer and no reason are refused by name and store
  nothing: measured_by stays Dina2491 afterwards.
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


class HeatMeasurerTypoWd2491Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Heat Site2491",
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
                "band_id": "B2491",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "45",
                "rest_minutes": "15",
                "action": "Shade and water2491",
            },
        )
        self.post_ok(
            "/heat",
            {
                "form": "reading",
                "reading_id": "H-2491",
                "site_id": "1",
                "area": "Deck2491",
                "measured_at": "2027-07-11 11:00",
                "wbgt": "29.5",
                "unit": "C",
                "workload": "heavy2491",
                "clothing_adjustment": "0.5",
                "measured_by": "Dnia2491",
                "notes": "",
            },
        )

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

    def row(self) -> Any:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT measured_by, wbgt, clothing_adjustment FROM heat_readings"
        ).fetchone()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "wbgt": "29.5",
            "clothing_adjustment": "0.5",
            "measured_by": "Dina2491",
            "reason": "spelling on the meter log2491",
            "actor": "Lead2491",
            "event_date": "2027-07-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/heat/1", fields)
        return str(status), str(body)

    def test_measurer_typo_corrected_numbers_stand(self) -> None:
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("Dina2491", "29.5", "0.5"))

        detail = self.get_ok("/heat/1")
        self.assertIn("by Dina2491", detail)
        self.assertIn("Dnia2491", detail)
        self.assertIn("spelling on the meter log2491", detail)
        self.assertIn("effective WBGT 30.0", detail)
        self.assertIn("45 work / 15 rest", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/heat.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["measured_by"], "Dina2491")
        self.assertEqual(rows[0]["effective_wbgt"], "30.0")

        for over, needle in (
            ({"measured_by": ""}, "measured_by is empty"),
            ({"reason": ""}, "reason is empty"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
            self.assertEqual(self.row()[0], "Dina2491")


if __name__ == "__main__":
    unittest.main()
