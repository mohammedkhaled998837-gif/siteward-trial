"""Weather board: weather stops per site at an entered moment.

Hand calculation first. No federal paragraph sets one weather
threshold for all construction work, so each stop's entered
threshold, unit, basis and comparison decide threshold met,
as on the register; OSHA weather-emergency guidance is at
https://www.osha.gov/emergency-preparedness/weather . Board
read as of 2027-02-10 12:00:
- Site A3572: WS-A1 wind 50 >= 45 met, 2027-02-10 09:00-10:30
  = 90 minutes, 4 workers, 360 worker-minutes, resumed;
  WS-A2 rain 5 at_or_above 10 not met, stopped 2027-02-09
  12:00, no resume, still stopped 1440 minutes by the moment,
  2 workers, 2880 worker-minutes; WS-A3 snow -2 at_or_below 0
  met, stopped 2027-02-10 11:00, resume 13:00 is after the
  moment so still stopped then, 60 minutes, 3 workers, 180
  worker-minutes; WS-A4 withdrawn; WS-A5 stops 2027-02-11,
  after the moment, enters no live count. Live 3, met 2,
  not met 1, still 2, resumed 1, minutes 1590, worker-minutes
  3420, met share 66.67%, oldest still WS-A2 at 1440 minutes.
- Site B3572: WS-B1 wind 30 >= 45 not met, 60 minutes,
  5 workers, 300 worker-minutes; WS-B2 wind 60 >= 45 met,
  60 minutes, 1 worker, 60 worker-minutes. Live 2, met 1,
  still 0, resumed 2, minutes 120, worker-minutes 360,
  share 50.00%.
- Site C3572: no stop, live 0, share undefined.
- Site =D3572: one withdrawn stop only, live 0, withdrawn 1,
  share undefined.
Totals: sites 4, with live stops 2, without 2, live 5, met 3,
not met 2, still 2, resumed 3, met share 60.00%, minutes
1710, worker-minutes 3780, withdrawn 2, started after 1.
CSV: header + 4 rows, asof in every row, formula site escaped.
Resuming WS-A2 at 2027-02-10 11:00 on its screen (1380
minutes, 2760 worker-minutes) moves the board: still 1,
resumed 4, minutes 1650, worker-minutes 3660.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10%2012%3A00"


class WeatherBoard3572Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3572", "Site B3572", "Site C3572", "=D3572"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.stop(
            "WS-A1-3572",
            "1",
            "wind",
            "50",
            "km/h",
            "45",
            "at_or_above",
            "2027-02-10 09:00",
            "2027-02-10 10:30",
            "4",
        )
        self.stop(
            "WS-A2-3572",
            "1",
            "rain",
            "5",
            "mm",
            "10",
            "at_or_above",
            "2027-02-09 12:00",
            "",
            "2",
        )
        self.stop(
            "WS-A3-3572",
            "1",
            "snow",
            "-2",
            "C",
            "0",
            "at_or_below",
            "2027-02-10 11:00",
            "2027-02-10 13:00",
            "3",
        )
        self.stop(
            "WS-A4-3572",
            "1",
            "wind",
            "70",
            "km/h",
            "45",
            "at_or_above",
            "2027-02-01 09:00",
            "2027-02-01 10:00",
            "2",
        )
        self.stop(
            "WS-A5-3572",
            "1",
            "wind",
            "70",
            "km/h",
            "45",
            "at_or_above",
            "2027-02-11 09:00",
            "",
            "2",
        )
        self.stop(
            "WS-B1-3572",
            "2",
            "<wind3572>",
            "30",
            "km/h",
            "45",
            "at_or_above",
            "2027-02-08 08:00",
            "2027-02-08 09:00",
            "5",
        )
        self.stop(
            "WS-B2-3572",
            "2",
            "wind",
            "60",
            "km/h",
            "45",
            "at_or_above",
            "2027-02-10 10:00",
            "2027-02-10 11:00",
            "1",
        )
        self.stop(
            "WS-D1-3572",
            "4",
            "wind",
            "70",
            "km/h",
            "45",
            "at_or_above",
            "2027-02-01 09:00",
            "2027-02-01 10:00",
            "2",
        )
        for stop_id in ("WS-A4-3572", "WS-D1-3572"):
            self.post_ok(
                f"/weather-stops/{self.pk(stop_id)}",
                {
                    "form": "withdraw",
                    "reason": "Recorded in error3572",
                    "actor": "Dina3572",
                    "event_date": "2027-02-02",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def stop(
        self,
        stop_id: str,
        site_id: str,
        condition: str,
        measured: str,
        unit: str,
        threshold: str,
        comparison: str,
        stopped: str,
        resumed: str,
        workers: str,
    ) -> None:
        self.post_ok(
            "/weather-stops",
            {
                "stop_id": stop_id,
                "site_id": site_id,
                "condition": condition,
                "measured_value": measured,
                "unit": unit,
                "threshold_value": threshold,
                "comparison": comparison,
                "threshold_basis": "Site weather plan3572",
                "work_stopped": "Roof work3572",
                "stopped_at": stopped,
                "resumed_at": resumed,
                "workers_affected": workers,
                "decided_by": "Ana3572",
                "notes": "",
            },
        )

    def pk(self, stop_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM weather_stops WHERE stop_id=?", (stop_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/weather-board?asof={ASOF}")
        self.assertIn("Weather board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("with live stops: 2", body)
        self.assertIn("without live stops: 2", body)
        self.assertIn("live: 5", body)
        self.assertIn("threshold met: 3", body)
        self.assertIn("threshold not met: 2", body)
        self.assertIn("still stopped: 2", body)
        self.assertIn("resumed: 3", body)
        self.assertIn("threshold-met share: 60.00%", body)
        self.assertIn("stopped minutes: 1710", body)
        self.assertIn("worker-minutes: 3780", body)
        self.assertIn("withdrawn: 2", body)
        self.assertIn("started after as-of: 1", body)
        self.assertIn("66.67%", body)
        self.assertIn("50.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3572", body)
        self.assertIn("WS-A2-3572", body)
        self.assertIn("1440 minutes", body)
        self.assertNotIn("<wind3572>", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/weather-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == "2027-02-10 12:00" for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3572", flat)
        self.assertIn("66.67%", flat)
        self.assertIn("undefined", flat)
        self.assertIn("1590", flat)
        self.assertIn("3420", flat)

        self.post_ok(
            f"/weather-stops/{self.pk('WS-A2-3572')}",
            {
                "form": "resume",
                "resumed_at": "2027-02-10 11:00",
                "actor": "Ana3572",
            },
        )
        body = self.get_ok(f"/weather-board?asof={ASOF}")
        self.assertIn("live: 5", body)
        self.assertIn("still stopped: 1", body)
        self.assertIn("resumed: 4", body)
        self.assertIn("stopped minutes: 1650", body)
        self.assertIn("worker-minutes: 3660", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/weather-board")
        self.assertIn("Enter the as-of moment", body)
        self.assertNotIn("threshold met: 3", body)
        self.assertNotIn("60.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/weather-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/weather-board?asof=not-a-moment")
        self.assertIn("not-a-moment", body)
        self.assertIn("No counts are shown", body)
