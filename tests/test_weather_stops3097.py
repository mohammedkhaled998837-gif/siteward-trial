"""Weather stoppage log: manager-entered threshold, measured value,
duration and worker-minutes computed, correct/withdraw/restore.

Hand calculation first (today 2027-01-11):
- WS-1 wind measured 52 km/h, threshold 45 at_or_above (site plan):
  threshold met. Stopped 2027-01-06 10:00, resumed 11:30 -> 90
  minutes, 14 workers -> 1260 worker-minutes.
- WS-2 lightning distance 8 km, threshold 10 at_or_below: met.
  13:00-13:45 -> 45 minutes, 6 workers -> 270 worker-minutes.
- WS-3 rain 18 mm, threshold 25 at_or_above: NOT met, named.
  15:00-15:20 -> 20 minutes, 4 workers -> 80 worker-minutes.
Totals: live 3, threshold met 2, not met 1, stopped minutes
90+45+20=155, worker-minutes 1260+270+80=1610.
- Correct WS-1 resumed 11:30 -> 12:00 with reason: 120 minutes,
  totals 185 minutes and 1680+270+80=2030 worker-minutes, old->new
  visible.
- Withdraw WS-3 with reason: live 2, minutes 165. Restore: live 3.
- Duplicate stop ID, blank threshold, unchosen comparison and
  resumed before stopped are refused by name, nothing saved.
- CSV: header + 3 rows, formula cells escaped.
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


class WeatherStops3097Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site3097",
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

    def create(self, **over: str) -> None:
        fields = {
            "stop_id": "WS-1",
            "site_id": "1",
            "condition": "wind",
            "measured_value": "52",
            "unit": "km/h",
            "threshold_value": "45",
            "comparison": "at_or_above",
            "threshold_basis": "Site weather plan3097 section 3",
            "work_stopped": "Tower crane and roof work",
            "stopped_at": "2027-01-06 10:00",
            "resumed_at": "2027-01-06 11:30",
            "workers_affected": "14",
            "decided_by": "Mona3097",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/weather-stops", fields)

    def test_weather_stop_week(self) -> None:
        self.create()
        self.create(
            stop_id="WS-2",
            condition="lightning distance",
            measured_value="8",
            unit="km",
            threshold_value="10",
            comparison="at_or_below",
            work_stopped="All outdoor work",
            stopped_at="2027-01-06 13:00",
            resumed_at="2027-01-06 13:45",
            workers_affected="6",
        )
        self.create(
            stop_id="WS-3",
            condition="rain",
            measured_value="18",
            unit="mm",
            threshold_value="25",
            work_stopped="Concrete pour",
            stopped_at="2027-01-06 15:00",
            resumed_at="2027-01-06 15:20",
            workers_affected="4",
            notes="=precaution3097",
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 3", body)
        self.assertIn("threshold met: 2", body)
        self.assertIn("threshold not met: 1", body)
        self.assertIn("stopped minutes: 155", body)
        self.assertIn("worker-minutes: 1610", body)
        self.assertIn("90 minutes", body)
        # Refusals save nothing.
        self.create(stop_id="ws-1")
        self.create(stop_id="WS-4", threshold_value="")
        self.create(stop_id="WS-5", comparison="")
        self.create(stop_id="WS-6", resumed_at="2027-01-06 09:00")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM weather_stops"), [(3,)])
        # Correct WS-1 resumed time.
        pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-1'")[0][0]
        self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "correct",
                "measured_value": "52",
                "threshold_value": "45",
                "resumed_at": "2027-01-06 12:00",
                "reason": "Crane log3097",
                "actor": "Mona3097",
                "event_date": "2027-01-07",
            },
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 185", body)
        self.assertIn("worker-minutes: 2030", body)
        detail = self.get_ok(f"/weather-stops/{pk}")
        self.assertIn("2027-01-06 11:30", detail)
        self.assertIn("2027-01-06 12:00", detail)
        # Withdraw and restore WS-3.
        pk3 = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-3'")[0][0]
        self.post_ok(
            f"/weather-stops/{pk3}",
            {
                "form": "withdraw",
                "reason": "Gauge misread3097",
                "actor": "Mona3097",
                "event_date": "2027-01-07",
            },
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 2", body)
        self.assertIn("stopped minutes: 165", body)
        self.post_ok(
            f"/weather-stops/{pk3}",
            {
                "form": "restore",
                "reason": "Gauge confirmed3097",
                "actor": "Mona3097",
                "event_date": "2027-01-08",
            },
        )
        self.assertIn("Live weather stops: 3", self.get_ok("/weather-stops"))
        # CSV export matches, formula escaped.
        status, _h, text = self.c.request("GET", "/weather-stops.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertIn("'=precaution3097", text)


if __name__ == "__main__":
    unittest.main()
