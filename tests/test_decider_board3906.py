"""Decider board: weather stops per decider at entered moment.

Hand calculation first (README, Weather stoppages: no federal
paragraph sets one weather threshold for all construction work,
so each stop's entered threshold and comparison decide
threshold met exactly as on the register, and no decider quota
or share target is assumed), as of 2027-02-10 12:00:
- "=Mona3906 <x>": WS-M1 site A wind 50 at_or_above 45 met,
  09:00-10:00, 5 workers (60 minutes, 300 worker-minutes,
  resumed); WS-M2 site B rain 10 at_or_below 20 met, stopped
  11:00, no resume, 2 workers (still stopped, 60 elapsed
  minutes, 120 worker-minutes); WS-M3 site A wind 30
  at_or_above 45 not met, 2027-02-09 12:00-13:00, 1 worker
  (60 minutes, 60 worker-minutes, resumed); WS-M4 withdrawn;
  WS-M5 stopped 2027-02-11, after the moment, apart. Live 3,
  met 2, not met 1, still 1, resumed 2, share 2/3 = 66.67%,
  sites 2, minutes 180, worker-minutes 480, oldest still
  WS-M2 60 minutes, latest live WS-M2 60 minutes before.
- Omar3906: WS-O1 site A, 5 at_or_below 10 met, 08:00-08:30,
  4 workers (30 minutes, 120 worker-minutes). Live 1, share
  100.00%, sites 1, latest 240 minutes before.
- Sara3906: WS-S1 withdrawn only. Live 0, share undefined.
- Lina3906: WS-L1 stopped 2027-02-12, after only. Live 0,
  share undefined.
Totals: deciders 4, live 4, met 3, not met 1, still 1,
resumed 3, share 3/4 = 75.00%, minutes 210, worker-minutes
600, withdrawn 2, started after as-of 2. CSV header + 4 rows,
asof in every row, formula decider escaped. Resuming WS-M2 at
11:30 on the weather screen moves the board: still 0, resumed
4, minutes 180, worker-minutes 540. Without as-of the share
is undefined and the CSV is refused by name; a bad moment is
named with no counts.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_gfci_board3529 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10 12:00"
MONA = "=Mona3906 <x>"


class DeciderBoard3906Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        for name in ("Site A3906", "Site B3906"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        rows = [
            # id, site, decider, measured, threshold, comparison,
            # stopped, resumed, workers, withdrawn
            (
                "WS-M1",
                1,
                MONA,
                "50",
                "45",
                "at_or_above",
                "2027-02-10 09:00",
                "2027-02-10 10:00",
                5,
                0,
            ),
            ("WS-M2", 2, MONA, "10", "20", "at_or_below", "2027-02-10 11:00", "", 2, 0),
            (
                "WS-M3",
                1,
                MONA,
                "30",
                "45",
                "at_or_above",
                "2027-02-09 12:00",
                "2027-02-09 13:00",
                1,
                0,
            ),
            (
                "WS-M4",
                1,
                MONA,
                "60",
                "45",
                "at_or_above",
                "2027-02-08 09:00",
                "2027-02-08 10:00",
                3,
                1,
            ),
            ("WS-M5", 1, MONA, "60", "45", "at_or_above", "2027-02-11 09:00", "", 3, 0),
            (
                "WS-O1",
                1,
                "Omar3906",
                "5",
                "10",
                "at_or_below",
                "2027-02-10 08:00",
                "2027-02-10 08:30",
                4,
                0,
            ),
            (
                "WS-S1",
                1,
                "Sara3906",
                "60",
                "45",
                "at_or_above",
                "2027-02-08 09:00",
                "",
                3,
                1,
            ),
            (
                "WS-L1",
                2,
                "Lina3906",
                "60",
                "45",
                "at_or_above",
                "2027-02-12 09:00",
                "",
                3,
                0,
            ),
        ]
        for (
            stop_id,
            site,
            decider,
            measured,
            threshold,
            comparison,
            stopped,
            resumed,
            workers,
            withdrawn,
        ) in rows:
            conn.execute(
                "INSERT INTO weather_stops(stop_id, site_id, condition, "
                "measured_value, unit, threshold_value, comparison, "
                "threshold_basis, work_stopped, stopped_at, resumed_at, "
                "workers_affected, decided_by, withdrawn) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    stop_id,
                    site,
                    "wind",
                    measured,
                    "km/h",
                    threshold,
                    comparison,
                    "Site plan3906",
                    "Roof work3906",
                    stopped,
                    resumed,
                    workers,
                    decider,
                    withdrawn,
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self, query: str = "?asof=2027-02-10%2012%3A00") -> str:
        status, _h, body = self.c.request("GET", f"/decider-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        for text in (
            "deciders: 4",
            "live: 4",
            "threshold met: 3",
            "threshold not met: 1",
            "still stopped: 1",
            "resumed: 3",
            "threshold-met share: 75.00%",
            "stopped minutes: 210",
            "worker-minutes: 600",
            "withdrawn: 2",
            "started after as-of: 2",
            "=Mona3906 &lt;x&gt;",
            "66.67%",
            "WS-M2",
            "60 minutes before",
            "Omar3906",
            "100.00%",
            "240 minutes before",
            "Sara3906",
            "Lina3906",
            "undefined",
            "no live stop",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<x>", body.replace("&lt;x&gt;", ""))

    def test_csv_screen_move_and_refusals(self) -> None:
        status, _h, body = self.c.request(
            "GET", "/decider-board.csv?asof=2027-02-10%2012%3A00"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3906 <x>", body)
        mona = next(r for r in rows[1:] if "Mona3906" in r[1])
        self.assertEqual(
            mona[2:11],
            ["3", "2", "1", "1", "2", "66.67%", "2", "180", "480"],
        )
        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM weather_stops WHERE stop_id='WS-M2'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/weather-stops/{pk}",
            {
                "form": "resume",
                "resumed_at": "2027-02-10 11:30",
                "actor": "Lead3906",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.board()
        for text in (
            "still stopped: 0",
            "resumed: 4",
            "stopped minutes: 180",
            "worker-minutes: 540",
        ):
            self.assertIn(text, body)
        body = self.board("")
        self.assertIn("undefined", body)
        status, _h, body = self.c.request("GET", "/decider-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40%2099%3A99")
        self.assertIn("not a valid", body)
        self.assertNotIn("deciders: 4", body)


if __name__ == "__main__":
    unittest.main()
