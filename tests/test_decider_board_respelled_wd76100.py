"""Decider board: a respelled decider is one row, counts stand.

Hand calculation first (today 2027-01-11, board as of
2027-01-11 12:00, stops recorded on the weather screen, one
site):
- WS-76100 decided by "Mona 76100": wind 52 at_or_above 45 met,
  stopped 2027-01-10 09:00, resumed 10:00 = 60 minutes,
  5 workers = 300 worker-minutes.
- WS-76101 decided by "mona  76100" (lowercase, double space --
  the same decider respelled): rain 10 at_or_below 20 met,
  stopped 2027-01-11 11:00, no resume = still stopped,
  60 elapsed minutes, 2 workers = 120 worker-minutes.
- WS-76102 decided by Omar76100: wind 30 at_or_above 45 not
  met, 2027-01-11 08:00-08:30 = 30 minutes, 4 workers = 120.
Board: deciders 2 (not 3), live 3, threshold met 2, not met 1,
still stopped 1, resumed 2, threshold-met share 66.67%,
stopped minutes 150, worker-minutes 540, withdrawn 0,
started after as-of 0. Mona's row: 2 live, 2 met, 0 not met,
1 still, 1 resumed, sites 1, 120 stopped minutes,
420 worker-minutes, oldest still WS-76101 60 minutes,
latest live WS-76101 60 minutes before, share 100.00%.
CSV header + 2 rows, decider "Mona 76100" once, live sums to 3.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-01-11%2012%3A00"


class DeciderBoardRespelledWd76100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Weather Site76100",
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
        self.stop(
            "WS-76100",
            "Mona 76100",
            "wind",
            "52",
            "km/h",
            "45",
            "at_or_above",
            "2027-01-10 09:00",
            "2027-01-10 10:00",
            "5",
        )
        self.stop(
            "WS-76101",
            "mona  76100",
            "rain",
            "10",
            "mm",
            "20",
            "at_or_below",
            "2027-01-11 11:00",
            "",
            "2",
        )
        self.stop(
            "WS-76102",
            "Omar76100",
            "wind",
            "30",
            "km/h",
            "45",
            "at_or_above",
            "2027-01-11 08:00",
            "2027-01-11 08:30",
            "4",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def stop(
        self,
        stop_id: str,
        decider: str,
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
                "site_id": "1",
                "condition": condition,
                "measured_value": measured,
                "unit": unit,
                "threshold_value": threshold,
                "comparison": comparison,
                "threshold_basis": "Site weather plan76100 section 3",
                "work_stopped": "Tower crane and roof work",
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
            "Mona 76100",
            (
                "2 live · 2 threshold met · 0 threshold not met · "
                "1 still stopped · 1 resumed · sites 1"
            ),
            "120 stopped minutes · 420 worker-minutes",
            "oldest still WS-76101 60 minutes",
            "latest live WS-76101 60 minutes before",
            "100.00%",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  76100", body)
        status, _h, text = self.c.request("GET", f"/decider-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 76100"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = next(r for r in rows[1:] if r[1] == "Mona 76100")
        self.assertEqual(
            mona[2:11], ["2", "2", "0", "1", "1", "100.00%", "1", "120", "420"]
        )
        self.assertEqual(mona[11:15], ["WS-76101", "60", "WS-76101", "60"])


if __name__ == "__main__":
    unittest.main()
