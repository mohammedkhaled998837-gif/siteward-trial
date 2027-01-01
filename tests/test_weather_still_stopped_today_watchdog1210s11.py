"""Weather stop never resumed stays named on Today.

Hand expectation first (today 2027-01-11, site opened 2026-12-01):
- WS-1210S11 lightning stopped crane lifts 2027-01-10 14:00, 12
  workers affected, decided by Dana1210S11, no resume: register
  still stopped, and Today names it the next morning.
- WS-1210S11B resumed 2027-01-09 11:30 after stopping 09:00
  (150 minutes): not named on Today.
- WS-1210S11C stopped today 2027-01-11 07:00, no resume yet:
  not named on the overnight list.
- Resuming WS-1210S11 at 2027-01-11 08:00 gives 18 hours =
  1080 minutes, 1080 x 12 = 12960 worker-minutes
  (register total 12960 + 150 x 6 = 13860), and Today
  no longer names it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherStillStoppedTodayTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S11",
                "street_address": "1 Way",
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

    def stop(self, **over: str) -> dict[str, str]:
        fields = {
            "stop_id": "WS-1210S11",
            "site_id": "1",
            "condition": "lightning",
            "measured_value": "8",
            "unit": "km",
            "threshold_value": "10",
            "comparison": "at_or_below",
            "threshold_basis": "site plan section 4",
            "work_stopped": "crane lifts",
            "stopped_at": "2027-01-10 14:00",
            "resumed_at": "",
            "workers_affected": "12",
            "decided_by": "Dana1210S11",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_overnight_weather_stop_named_on_today_until_resumed(self) -> None:
        self.post_ok("/weather-stops", self.stop())
        self.post_ok(
            "/weather-stops",
            self.stop(
                stop_id="WS-1210S11B",
                condition="wind",
                measured_value="55",
                unit="km/h",
                threshold_value="50",
                comparison="at_or_above",
                work_stopped="scaffold work",
                stopped_at="2027-01-09 09:00",
                resumed_at="2027-01-09 11:30",
                workers_affected="6",
            ),
        )
        self.post_ok(
            "/weather-stops",
            self.stop(
                stop_id="WS-1210S11C",
                condition="rain",
                measured_value="20",
                unit="mm",
                threshold_value="15",
                comparison="at_or_above",
                work_stopped="concrete pour",
                stopped_at="2027-01-11 07:00",
                workers_affected="9",
            ),
        )
        register = self.get_ok("/weather-stops")
        self.assertIn("still stopped: 2", register)
        self.assertIn("150 minutes", register)

        home = self.get_ok("/")
        self.assertIn("WS-1210S11", home)
        self.assertIn("crane lifts", home)
        self.assertIn("Alpha1210S11", home)
        self.assertIn("2027-01-10 14:00", home)
        self.assertIn("Dana1210S11", home)
        self.assertIn("12 workers affected", home)
        self.assertNotIn("WS-1210S11B", home)
        self.assertNotIn("WS-1210S11C", home)

        pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-1210S11'")[0][0]
        self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-11 08:00",
                "actor": "Dana1210S11",
            },
        )
        register = self.get_ok("/weather-stops")
        self.assertIn("1080 minutes", register)
        self.assertIn("worker-minutes: 13860", register)
        self.assertNotIn("WS-1210S11<", self.get_ok("/"))


if __name__ == "__main__":
    unittest.main()
