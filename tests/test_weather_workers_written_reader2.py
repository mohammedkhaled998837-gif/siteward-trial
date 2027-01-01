"""Weather stop workers_affected written as a huge number.

Hand calculation first (today 2027-01-11): each stop runs
2027-01-06 10:00 to 11:30, which is 90 minutes.
- Workers written as 5000 zeros before 12 is the number 12, so
  the stop records 12 workers and 90 * 12 = 1080 worker-minutes.
- Workers written as 5000 Arabic-Indic zeros before the
  Arabic-Indic digits for 12 is also 12: another 1080
  worker-minutes.
- An Arabic-Indic zero is zero workers, recorded as 0, so the
  three stops total 270 stopped minutes and 2160 worker-minutes.
- A superscript two, 5000 nines and 1000000000 (past the
  nine-digit count the page has always accepted) are not a
  usable worker count: each is refused naming workers_affected,
  and no record is saved for any of them.
Each stop names different work stopped, so the identical-stop
refusal (same site, condition, work and stopped time, c5cdea3a)
does not merge them; the totals above are unchanged.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WeatherWorkersWrittenReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Weather Workers Site",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, stop_id: str, workers: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/weather-stops",
            {
                "stop_id": stop_id,
                "site_id": "1",
                "condition": "wind",
                "measured_value": "52",
                "unit": "km/h",
                "threshold_value": "45",
                "comparison": "at_or_above",
                "threshold_basis": "Site weather plan section 3",
                "work_stopped": f"Tower crane and roof work ({stop_id})",
                "stopped_at": "2027-01-06 10:00",
                "resumed_at": "2027-01-06 11:30",
                "workers_affected": workers,
                "decided_by": "Site manager",
                "notes": "",
            },
        )
        return status, str(body)

    def test_written_workers_read_by_value(self) -> None:
        status, body = self.create("WS-PAD", "0" * 5000 + "12")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, body = self.create("WS-AR", "٠" * 5000 + "١٢")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, body = self.create("WS-ZERO", "٠")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT stop_id, workers_affected FROM weather_stops ORDER BY id"),
            [("WS-PAD", 12), ("WS-AR", 12), ("WS-ZERO", 0)],
        )
        status, _h, body = self.c.request("GET", "/weather-stops")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("stopped minutes: 270", body)
        self.assertIn("worker-minutes: 2160", body)

        for stop_id, workers in (
            ("WS-SUPER", "²"),
            ("WS-HUGE", "9" * 5000),
            ("WS-OVER", "1000000000"),
        ):
            status, body = self.create(stop_id, workers)
            self.assertTrue(status.startswith("200"), (stop_id, status))
            self.assertIn("workers_affected", body)
            self.assertIn("is not a whole number", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM weather_stops"), [(3,)])


if __name__ == "__main__":
    unittest.main()
