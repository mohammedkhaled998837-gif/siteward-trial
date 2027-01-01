"""A weather decider correction dated after today is refused.

Hand calculation first (today 2027-01-11, site opened 2026-12-01):
- WS-1540S6 wind 52 vs at_or_above 45 km/h, stopped 2027-01-06 08:00,
  resumed 2027-01-06 10:00, 12 workers, decided by Mona1540S6:
  120 minutes and 120 * 12 = 1440 worker-minutes.
- Correcting the decider to Dana1540S6 with event_date 2027-01-12
  dates the correction tomorrow, a day that has not happened; every
  other weather correction refuses that through the shared door.
  Expected: refused naming event_date 2027-01-12 after today
  2027-01-11, decider stays Mona1540S6, no correction note.
- Control: the same correction dated 2027-01-11 stands, decider
  Dana1540S6.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherDeciderFuture1540Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site1540S6",
                "street_address": "9 Gale Way",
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
            "/weather-stops",
            {
                "stop_id": "WS-1540S6",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan1540S6 section 3",
                "work_stopped": "Tower crane and roof work",
                "stopped_at": "2027-01-06 08:00",
                "resumed_at": "2027-01-06 10:00",
                "workers_affected": "12",
                "decided_by": "Mona1540S6",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM weather_stops")[0][0])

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

    def test_decider_correction_dated_tomorrow_refused(self) -> None:
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 120", body)
        self.assertIn("worker-minutes: 1440", body)
        refused = self.post_ok(
            f"/weather-stops/{self.pk}",
            {
                "form": "correct_decider",
                "decided_by": "Dana1540S6",
                "reason": "Decider typo1540S6",
                "actor": "Mona1540S6",
                "event_date": "2027-01-12",
            },
        )
        self.assertIn("event_date 2027-01-12 is after today", refused)
        self.assertEqual(
            self.sql("SELECT decided_by, correction_note FROM weather_stops"),
            [("Mona1540S6", "")],
        )
        # Control: dated today, the same correction stands.
        self.post_ok(
            f"/weather-stops/{self.pk}",
            {
                "form": "correct_decider",
                "decided_by": "Dana1540S6",
                "reason": "Decider typo1540S6",
                "actor": "Mona1540S6",
                "event_date": "2027-01-11",
            },
        )
        rows = self.sql("SELECT decided_by, correction_note FROM weather_stops")
        self.assertEqual(rows[0][0], "Dana1540S6")
        self.assertIn("2027-01-11", rows[0][1])


if __name__ == "__main__":
    unittest.main()
