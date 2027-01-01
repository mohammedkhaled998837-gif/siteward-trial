"""Closing a site before a standing weather resume is refused.

Hand calculation first (today 2027-01-11): Alpha1050S7 opened
2026-12-01. WS-1050S7 wind 60 vs 50 km/h, stopped
2027-01-06 09:00, resumed 2027-01-10 11:00, 4 workers:
4 days 2 hours = 5880 stopped minutes, 23520 worker-minutes,
live 1. Closing Alpha1050S7 on 2027-01-08 would strand the
2027-01-10 resume after closure, so it is refused naming
"weather resume 2027-01-10"; the site stays open and the
minutes stand. Beta1050S7's WS-1050S7B stopped
2027-01-06 09:00, resumed 2027-01-07 10:00, 2 workers:
1500 minutes, 3000 worker-minutes; withdrawn, it does not
block closing Beta1050S7 on 2027-01-08. Closing Alpha1050S7
on the resume day 2027-01-10 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteCloseWeatherResumeWatchdog1050S7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1050S7", "Beta1050S7"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def stop(
        self, stop_id: str, site_id: str, resumed: str, workers: str
    ) -> dict[str, str]:
        return {
            "stop_id": stop_id,
            "site_id": site_id,
            "condition": "wind1050S7",
            "measured_value": "60",
            "unit": "km/h",
            "threshold_value": "50",
            "comparison": "at_or_above",
            "threshold_basis": "Site weather plan1050S7 section 3",
            "work_stopped": "Tower crane1050S7",
            "stopped_at": "2027-01-06 09:00",
            "resumed_at": resumed,
            "workers_affected": workers,
            "decided_by": "Mona1050S7",
            "notes": "",
        }

    def test_close_before_standing_resume_refused(self) -> None:
        self.post_ok(
            "/weather-stops",
            self.stop("WS-1050S7", "1", "2027-01-10 11:00", "4"),
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 1", body)
        self.assertIn("stopped minutes: 5880", body)
        self.assertIn("worker-minutes: 23520", body)

        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S7"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("weather resume 2027-01-10", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 1", body)
        self.assertIn("stopped minutes: 5880", body)
        self.assertIn("worker-minutes: 23520", body)

        # A withdrawn stop's resume does not block closure.
        self.post_ok(
            "/weather-stops",
            self.stop("WS-1050S7B", "2", "2027-01-07 10:00", "2"),
        )
        pk_b = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-1050S7B'")[0][0]
        self.post_ok(
            f"/weather-stops/{pk_b}",
            {
                "form": "withdraw",
                "reason": "entered twice1050S7",
                "actor": "Mona1050S7",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S7"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-08",)],
        )

        # Closing on the resume day itself stands.
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-10", "closure_reason": "work finished1050S7"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-10",)],
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 1", body)
        self.assertIn("stopped minutes: 5880", body)
        self.assertIn("worker-minutes: 23520", body)


if __name__ == "__main__":
    unittest.main()
