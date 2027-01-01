"""Work resumed after its site closed is refused by name.

Hand calculation first (today 2027-01-11): Alpha122500 opened
2026-12-01 and closed 2027-01-08. WS-122500 stopped
2027-01-07 09:00 with 4 workers, not yet resumed: live 1,
stopped minutes 0, worker-minutes 0. Resuming 2027-01-09 10:00
is after closure: refused naming Alpha122500 and 2027-01-08,
minutes stay 0/0. Resuming 2027-01-08 11:00 stands: 26 hours
= 1560 stopped minutes, 1560 x 4 = 6240 worker-minutes.
Correcting the resume to 2027-01-09 10:00 is refused the same
and 2027-01-08 11:00 stands. Creating WS-122501 stopped
2027-01-07 12:00 and resumed 2027-01-09 10:00 at Alpha122500
is refused the same; live stays 1. Beta122500 opened
2027-01-05: WS-122502 stopped 2027-01-09 09:00, resumed
2027-01-09 10:00, 2 workers stands: live 2, totals
1560+60=1620 stopped minutes, 6240+120=6360 worker-minutes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherResumeSiteLifeWatchdog0703Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha122500", "2026-12-01"),
            ("Beta122500", "2027-01-05"),
        ):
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
                    "opened_date": opened,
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def stop(self, stop_id: str, site_id: str, stopped: str, resumed: str) -> dict:
        return {
            "stop_id": stop_id,
            "site_id": site_id,
            "condition": "wind122500",
            "measured_value": "60",
            "unit": "km/h",
            "threshold_value": "50",
            "comparison": "at_or_above",
            "threshold_basis": "Site weather plan122500 section 3",
            "work_stopped": "Tower crane122500",
            "stopped_at": stopped,
            "resumed_at": resumed,
            "workers_affected": "4" if site_id == "1" else "2",
            "decided_by": "Mona122500",
            "notes": "",
        }

    def test_resume_after_closure_refused(self) -> None:
        self.post_ok(
            "/weather-stops",
            self.stop("WS-122500", "1", "2027-01-07 09:00", ""),
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished122500"},
        )
        pk = self.sql("SELECT id FROM weather_stops WHERE stop_id='WS-122500'")[0][0]
        self.refused(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-09 10:00",
                "actor": "Mona122500",
            },
            "Alpha122500",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql(f"SELECT resumed_at FROM weather_stops WHERE id={pk}"),
            [("",)],
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 1", body)
        self.assertIn("stopped minutes: 0", body)
        self.assertIn("worker-minutes: 0", body)
        self.post_ok(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-01-08 11:00",
                "actor": "Mona122500",
            },
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("stopped minutes: 1560", body)
        self.assertIn("worker-minutes: 6240", body)
        self.refused(
            f"/weather-stops/{pk}",
            {
                "form": "correct",
                "measured_value": "60",
                "threshold_value": "50",
                "resumed_at": "2027-01-09 10:00",
                "reason": "Crane log122500",
                "actor": "Mona122500",
                "event_date": "2027-01-10",
            },
            "Alpha122500",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql(f"SELECT resumed_at FROM weather_stops WHERE id={pk}"),
            [("2027-01-08 11:00",)],
        )
        self.refused(
            "/weather-stops",
            self.stop("WS-122501", "1", "2027-01-07 12:00", "2027-01-09 10:00"),
            "Alpha122500",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM weather_stops WHERE withdrawn=0"),
            [(1,)],
        )
        self.post_ok(
            "/weather-stops",
            self.stop("WS-122502", "2", "2027-01-09 09:00", "2027-01-09 10:00"),
        )
        body = self.get_ok("/weather-stops")
        self.assertIn("Live weather stops: 2", body)
        self.assertIn("stopped minutes: 1620", body)
        self.assertIn("worker-minutes: 6360", body)


if __name__ == "__main__":
    unittest.main()
