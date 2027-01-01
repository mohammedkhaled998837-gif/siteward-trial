"""Decider board: a respelled decider is one row, counts stand.

Hand calculation first (today 2027-01-11, board as of
2027-01-11 12:00, stops recorded on the weather screen, one
site):
- WS-76000A decided by "Mona 76000": wind 50 at_or_above 45
  met, 09:00-10:00, 5 workers (60 minutes, 300
  worker-minutes, resumed).
- WS-76000B decided by "mona  76000" (lowercase, double space
  -- the same decider respelled): rain 10 at_or_below 20 met,
  stopped 11:00, no resume, 2 workers (still stopped, 60
  elapsed minutes, 120 worker-minutes).
- WS-76000C decided by Omar76000: wind 30 at_or_above 45 not
  met, 08:00-08:30, 4 workers (30 minutes, 120
  worker-minutes, resumed).
Board: deciders 2 (not 3), live 3, threshold met 2, not met
1, still stopped 1, resumed 2, share 2/3 = 66.67%, stopped
minutes 150, worker-minutes 540, withdrawn 0, after as-of 0.
Mona's row: 2 live, 2 met, 0 not met, 1 still, 1 resumed,
share 100.00%, sites 1, 120 minutes, 420 worker-minutes,
oldest still WS-76000B 60 minutes, latest live WS-76000B 60
minutes before. CSV header + 2 rows, decider "Mona 76000"
once, live sums to 3.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-01-11%2012%3A00"


class DeciderBoardRespelledWd76000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Site76000", **SITE})
        self.stop(
            "WS-76000A",
            "Mona 76000",
            "wind",
            "50",
            "45",
            "at_or_above",
            "2027-01-11 09:00",
            "2027-01-11 10:00",
            "5",
        )
        self.stop(
            "WS-76000B",
            "mona  76000",
            "rain",
            "10",
            "20",
            "at_or_below",
            "2027-01-11 11:00",
            "",
            "2",
        )
        self.stop(
            "WS-76000C",
            "Omar76000",
            "wind",
            "30",
            "45",
            "at_or_above",
            "2027-01-11 08:00",
            "2027-01-11 08:30",
            "4",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def stop(
        self,
        stop_id: str,
        decider: str,
        condition: str,
        measured: str,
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
                "site_id": "1",
                "condition": condition,
                "measured_value": measured,
                "unit": "km/h",
                "threshold_value": threshold,
                "comparison": comparison,
                "threshold_basis": "Site plan76000",
                "work_stopped": "Roof work76000",
                "stopped_at": stopped,
                "resumed_at": resumed,
                "workers_affected": workers,
                "decided_by": decider,
                "notes": "",
            },
        )

    def test_respelled_decider_is_one_row(self) -> None:
        status, _h, body = self.c.request("GET", f"/decider-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "deciders: 2",
            "live: 3",
            "threshold met: 2",
            "threshold not met: 1",
            "still stopped: 1",
            "resumed: 2",
            "threshold-met share: 66.67%",
            "stopped minutes: 150",
            "worker-minutes: 540",
            "withdrawn: 0",
            "started after as-of: 0",
            "Mona 76000",
            (
                "2 live · 2 threshold met · 0 threshold not met · "
                "1 still stopped · 1 resumed · sites 1"
            ),
            (
                "120 stopped minutes · 420 worker-minutes · "
                "oldest still WS-76000B 60 minutes · "
                "latest live WS-76000B 60 minutes before"
            ),
            "100.00%",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  76000", body)
        status, _h, text = self.c.request("GET", f"/decider-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 76000"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = next(r for r in rows[1:] if r[1] == "Mona 76000")
        self.assertEqual(
            mona[2:12],
            ["2", "2", "0", "1", "1", "100.00%", "1", "120", "420", "WS-76000B"],
        )


if __name__ == "__main__":
    unittest.main()
