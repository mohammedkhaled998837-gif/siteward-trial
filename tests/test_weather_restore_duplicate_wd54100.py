"""Restoring a withdrawn weather stop identical to a live one refused.

Hand calculation first (today 2027-01-11):
- WS-54100 site 1: wind 52 km/h vs 45 at_or_above, work
  stopped "Tower crane54100", 2027-01-06 10:00 -> 11:30 =
  90 minutes, 14 workers = 1260 worker-minutes. Live 1.
- Withdraw WS-54100, re-record the same stop as WS-54100C:
  accepted, withdrawn does not block. Live 1, 90, 1260.
- Restoring WS-54100 must be refused naming WS-54100C; live
  stays 1, minutes 90, worker-minutes 1260, never 180/2520.
- Different work WS-54100E "Roof work54100" 10:00 -> 11:00
  = 60 minutes, 5 workers = 300: live 2, 150, 1560.
- Withdraw WS-54100C, restore WS-54100: accepted. Live 2,
  minutes 150, worker-minutes 1560, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherRestoreDuplicateWd54100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Weather Site54100",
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
            "stop_id": "WS-54100",
            "site_id": "1",
            "condition": "wind",
            "measured_value": "52",
            "unit": "km/h",
            "threshold_value": "45",
            "comparison": "at_or_above",
            "threshold_basis": "Site weather plan54100 section 3",
            "work_stopped": "Tower crane54100",
            "stopped_at": "2027-01-06 10:00",
            "resumed_at": "2027-01-06 11:30",
            "workers_affected": "14",
            "decided_by": "Mona54100",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/weather-stops", fields)
        return status, str(body)

    def act(self, stop_id: str, form: str) -> tuple[str, str]:
        pk = self.sql(f"SELECT id FROM weather_stops WHERE stop_id='{stop_id}'")[0][0]
        status, _h, body = self.c.post(
            f"/weather-stops/{pk}",
            {
                "form": form,
                "reason": f"{form}54100",
                "actor": "Mona54100",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def totals(self) -> tuple[int, int, int, int]:
        rows = self.sql(
            "SELECT stopped_at, resumed_at, workers_affected, withdrawn "
            "FROM weather_stops"
        )
        minutes = 0
        worker_minutes = 0
        live = 0
        withdrawn = 0
        for stopped, resumed, workers, gone in rows:
            if gone:
                withdrawn += 1
                continue
            live += 1
            span = (
                int(resumed[11:13]) * 60
                + int(resumed[14:16])
                - int(stopped[11:13]) * 60
                - int(stopped[14:16])
            )
            minutes += span
            worker_minutes += span * int(workers)
        return live, minutes, worker_minutes, withdrawn

    def test_restore_identical_live_stop_refused(self) -> None:
        status, body = self.create()
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (1, 90, 1260, 0))

        status, body = self.act("WS-54100", "withdraw")
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        status, body = self.create(stop_id="WS-54100C")
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (1, 90, 1260, 1))

        status, body = self.act("WS-54100", "restore")
        self.assertIn("WS-54100C", body)
        self.assertEqual(self.totals(), (1, 90, 1260, 1))

        status, body = self.create(
            stop_id="WS-54100E",
            work_stopped="Roof work54100",
            resumed_at="2027-01-06 11:00",
            workers_affected="5",
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (2, 150, 1560, 1))

        status, body = self.act("WS-54100C", "withdraw")
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        status, body = self.act("WS-54100", "restore")
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.assertEqual(self.totals(), (2, 150, 1560, 1))


if __name__ == "__main__":
    unittest.main()
