"""Heat reading dated after today is refused, counts stand.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha1004P12 opened 2026-12-01. Band B1004P12: WBGT C 28 or
  above, 30 work / 30 rest.
- Reading H1004P12-A measured 2027-01-11 11:00, WBGT 29.5 +
  adjustment 0.5 = effective 30.0 >= 28, in band B1004P12.
  Live readings 1, in a band 1, below lowest 0.
- Reading H1004P12-B measured 2027-01-12 11:00 (tomorrow), same
  29.5 + 0.5 = 30.0: refused naming 2027-01-12 and today
  2027-01-11; live readings stay 1, in a band stay 1.
- Control H1004P12-C measured 2027-01-10 11:00, WBGT 26.0 + 0.5 =
  26.5 < 28: stands below the lowest band.
  Final: live 2, in a band 1, below lowest 1, bands 1.
"""

import os
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatReadingFutureWatchdog1004P12Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c: Any = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1004P12",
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
                "band_id": "B1004P12",
                "site_id": "1",
                "wbgt_at_least": "28",
                "unit": "C",
                "work_minutes": "30",
                "rest_minutes": "30",
                "action": "Shade and water1004P12",
            },
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _headers, body = self.c.post(path, fields)
        self.assertEqual(status, "303 See Other", body)

    def reading(self, reading_id: str, measured_at: str, wbgt: str) -> tuple[str, str]:
        status, _headers, body = self.c.post(
            "/heat",
            {
                "form": "reading",
                "reading_id": reading_id,
                "site_id": "1",
                "area": "Deck1004P12",
                "measured_at": measured_at,
                "wbgt": wbgt,
                "unit": "C",
                "workload": "heavy1004P12",
                "clothing_adjustment": "0.5",
                "measured_by": "Dina1004P12",
                "notes": "",
            },
        )
        return status, body

    def test_reading_dated_tomorrow_refused(self) -> None:
        status, body = self.reading("H1004P12-A", "2027-01-11 11:00", "29.5")
        self.assertEqual(status, "303 See Other", body)
        _status, _headers, page = self.c.request("GET", "/heat")
        self.assertIn("Heat readings: 1", page)
        self.assertIn("in a band: 1", page)
        self.assertIn("below the lowest band entered: 0", page)

        status, body = self.reading("H1004P12-B", "2027-01-12 11:00", "29.5")
        self.assertNotEqual(status, "303 See Other", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        _status, _headers, page = self.c.request("GET", "/heat")
        self.assertIn("Heat readings: 1", page)
        self.assertIn("in a band: 1", page)
        self.assertNotIn("H1004P12-B", page)

        status, body = self.reading("H1004P12-C", "2027-01-10 11:00", "26.0")
        self.assertEqual(status, "303 See Other", body)
        _status, _headers, page = self.c.request("GET", "/heat")
        self.assertIn("Heat readings: 2", page)
        self.assertIn("in a band: 1", page)
        self.assertIn("below the lowest band entered: 1", page)
        self.assertIn("schedule bands: 1", page)


if __name__ == "__main__":
    unittest.main()
