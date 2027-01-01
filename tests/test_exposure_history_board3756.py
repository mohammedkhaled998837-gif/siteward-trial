"""Exposure history board: sample history events per type.

Hand calculation first (README, Exposure monitoring: limit
entered from the cited standard, e.g. 1926.1153 silica or
1926.52 noise, no event share assumed), as of 2027-02-10,
today 2027-02-03 for the convert event:
- =EX3756 silica 62/50 over: converted 2027-02-03, corrected
  62 -> 60 on 2027-02-05 by =Vera <3756>.
- EX2-3756 noise 88/90: corrected 88 -> 92 on 2027-02-04.
- EX3-3756 silica 50/50: withdrawn 2027-02-06, restored
  2027-02-07.
- EX4-3756: withdrawn 2027-02-15, after the date, apart.
Totals: types 4, events 5, samples touched 3, after as-of 1.
converted 1 (20.00%, 1 sample), corrected 2 (40.00%,
2 samples, latest =EX3756 2027-02-05), withdraw 1 (20.00%),
restore 1 (20.00%). Early 2027-02-01: events 0, share
undefined, after 6. CSV header + 4 rows, asof in every row,
formula sample id escaped. Withdrawing EX2-3756 on the sample
screen dated 2027-02-10 moves the board: events 6,
withdraw 2 (33.33%), converted 16.67%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class ExposureHistoryBoard3756Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 2, 3)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok("/sites", {"name": "Site A3756", **SITE})
        self.add("=EX3756", "62", "50")
        self.add("EX2-3756", "88", "90", agent="Noise", unit="dBA")
        self.add("EX3-3756", "50", "50")
        self.add("EX4-3756", "40", "50")
        self.post_ok(
            f"/exposure/{self.pk('=EX3756')}",
            {
                "form": "convert",
                "title": "Wet cutting3756",
                "owner": "Nadia3756",
                "due_date": "2027-02-20",
            },
        )
        self.event(
            "EX2-3756",
            "correct",
            "2027-02-04",
            measured_value="92",
            limit_value="90",
        )
        self.event(
            "=EX3756",
            "correct",
            "2027-02-05",
            actor="=Vera <3756>",
            measured_value="60",
            limit_value="50",
        )
        self.event("EX3-3756", "withdraw", "2027-02-06")
        self.event("EX3-3756", "restore", "2027-02-07")
        self.event("EX4-3756", "withdraw", "2027-02-15")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def pk(self, sample_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM exposure_samples WHERE sample_id=?", (sample_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def post_ok(self, path, fields) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, sample_id, measured, limit, agent="Silica3756", unit="ug/m3"):
        self.post_ok(
            "/exposure",
            {
                "sample_id": sample_id,
                "site_id": "1",
                "agent": agent,
                "task_area": "Cutting bay3756",
                "sampled_date": "2027-02-01",
                "sampled_by": "Lab3756",
                "worker_or_area": "Saw operator3756",
                "measured_value": measured,
                "unit": unit,
                "limit_value": limit,
                "limit_basis": "29 CFR 1926.1153 PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )

    def event(self, sample_id, form, when, actor="Pat3756", **extra):
        self.today = max(self.today, date.fromisoformat(when))
        fields = {
            "form": form,
            "reason": f"{form} reason3756",
            "actor": actor,
            "event_date": when,
        }
        fields.update(extra)
        self.post_ok(f"/exposure/{self.pk(sample_id)}", fields)

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/exposure-history-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Exposure history board",
            "types: 4",
            "events: 5",
            "samples touched: 3",
            "after as-of: 1",
            "20.00%",
            "40.00%",
            "=EX3756",
            "&lt;3756&gt;",
            "/exposure-history-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        early = self.board("?asof=2027-02-01")
        self.assertIn("events: 0", early)
        self.assertIn("undefined", early)
        self.assertIn("after as-of: 6", early)
        self.assertIn("none by then", early)
        status, _h, text = self.c.request(
            "GET", f"/exposure-history-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=EX3756", text)
        self.event("EX2-3756", "withdraw", "2027-02-10")
        moved = self.board()
        self.assertIn("events: 6", moved)
        self.assertIn("33.33%", moved)
        self.assertIn("16.67%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("events:", bad)
        _status, _h, text = self.c.request("GET", "/exposure-history-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
