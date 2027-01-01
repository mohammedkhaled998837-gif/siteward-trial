"""Identical weather stop resubmitted under a new ID refused.

Hand calculation first (today 2027-01-11):
- WS-7300 site 1: wind 52 km/h vs 45 at_or_above (met), work
  stopped "Tower crane7300", 2027-01-06 10:00 -> 11:30 =
  90 minutes, 14 workers = 1260 worker-minutes. Live 1.
- Same stop again as WS-7300B (same site, condition, work
  stopped, stopped_at): refused by name naming WS-7300;
  live stays 1, minutes 90, worker-minutes 1260, never
  doubled to 180 / 2520.
- Different work stopped same site and time ("Roof
  work7300", 10:00 -> 11:00 = 60 minutes, 5 workers = 300):
  accepted. Live 2, minutes 150, worker-minutes 1560.
- Withdraw WS-7300, then re-record the crane stop: accepted,
  because the withdrawn stop no longer counts. Live 2,
  minutes 150, worker-minutes 1560.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherDuplicateStopWd7300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Weather Site7300",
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
        self.assertTrue(status.startswith(("200", "303")), body[-400:])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "stop_id": "WS-7300",
            "site_id": "1",
            "condition": "wind",
            "measured_value": "52",
            "unit": "km/h",
            "threshold_value": "45",
            "comparison": "at_or_above",
            "threshold_basis": "Site weather plan7300 section 3",
            "work_stopped": "Tower crane7300",
            "stopped_at": "2027-01-06 10:00",
            "resumed_at": "2027-01-06 11:30",
            "workers_affected": "14",
            "decided_by": "Mona7300",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/weather-stops", fields)
        return status, str(body)

    def totals(self) -> tuple[int, int, int]:
        rows = self.sql(
            "SELECT stopped_at, resumed_at, workers_affected "
            "FROM weather_stops WHERE withdrawn=0"
        )
        minutes = 0
        worker_minutes = 0
        for stopped, resumed, workers in rows:
            span = (
                int(resumed[11:13]) * 60
                + int(resumed[14:16])
                - int(stopped[11:13]) * 60
                - int(stopped[14:16])
            )
            minutes += span
            worker_minutes += span * int(workers)
        return len(rows), minutes, worker_minutes

    def test_identical_stop_resubmitted_refused(self) -> None:
        status, body = self.create()
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (1, 90, 1260))

        status, body = self.create(stop_id="WS-7300B")
        self.assertIn("WS-7300", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.totals(), (1, 90, 1260))

        status, body = self.create(
            stop_id="WS-7300C",
            work_stopped="Roof work7300",
            resumed_at="2027-01-06 11:00",
            workers_affected="5",
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (2, 150, 1560))

        pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-7300'")[0][0]
        status, _h, body = self.c.post(
            f"/weather-stops/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice7300",
                "actor": "Mona7300",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        status, body = self.create(stop_id="WS-7300D")
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (2, 150, 1560))


if __name__ == "__main__":
    unittest.main()
