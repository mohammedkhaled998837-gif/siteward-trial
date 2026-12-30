"""Weather stop/resume happened moments typed tomorrow refused.

Hand expectation, today 2027-01-11: a weather stop and a resume
are things that happened. A stop typed one day late
(2027-01-12 10:00, the usual typo) is refused naming the moment
and today, and nothing is stored; a resume tomorrow on a stop
recorded today is likewise refused and the stop stays open.
Otherwise tomorrow's stoppage minutes and worker-minutes are
counted before the weather happened. A stop today that resumed
today records normally: 10:00 to 11:30 is 90 minutes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherFutureDatesReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha','2027-01-01')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, stopped_at: str, resumed_at: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/weather-stops",
            {
                "stop_id": "WS-1",
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan section 3",
                "work_stopped": "Tower crane and roof work",
                "stopped_at": stopped_at,
                "resumed_at": resumed_at,
                "workers_affected": "14",
                "decided_by": "Mona",
                "notes": "",
            },
        )
        return status, str(body)

    def test_tomorrow_stop_and_resume_refused_today_records(self) -> None:
        _status, body = self.create("2027-01-12 10:00", "2027-01-12 11:30")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM weather_stops"), [(0,)])

        status, _body = self.create("2027-01-11 10:00", "")
        self.assertTrue(status.startswith("303"), status)
        pk = self.sql("SELECT id FROM weather_stops")[0][0]
        _status, _h, raw = self.c.post(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-12 11:30",
                "actor": "Mona",
            },
        )
        body = str(raw)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT resumed_at FROM weather_stops"), [("",)])

        status, _h, _body = self.c.post(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-11 11:30",
                "actor": "Mona",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT stopped_at,resumed_at FROM weather_stops"),
            [("2027-01-11 10:00", "2027-01-11 11:30")],
        )
