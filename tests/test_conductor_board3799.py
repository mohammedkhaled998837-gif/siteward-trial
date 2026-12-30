"""Conductor board: emergency drills per conductor at a date.

Hand calculation first (README, Emergency drills: 29 CFR
1926.35(b)(3) procedures to account for all employees after
evacuation and (e) training/review; that text sets no drill
frequency, evacuation-time target or conductor quota, so none
is assumed), as of 2027-02-10:
- =Mona3799 <b>Lead</b>: DR1-3799 at A 2027-01-20 expected 10
  accounted 9, one finding converted; DR2-3799 at B 2027-02-01
  expected 5 accounted 5, one finding open; DR3-3799 at A
  2027-02-05 withdrawn (apart); DR4-3799 at A 2027-02-15 after
  the date (apart). Live 2, expected 15, accounted 14, share
  93.33%, sites 2, findings 2, converted 1, latest DR2-3799
  9 days before the date.
- Omar3799: DR5-3799 at A 2027-02-08 expected 4 accounted 2.
  Live 1, share 50.00%, latest 2 days before.
- Sara3799: DR6-3799 at B 2027-02-20 only, after the date.
  Live 0, share undefined, no live drill by then.
Totals: conductors 3, live drills 3, withdrawn 1, after
as-of 2, expected 19, accounted 16, accounted share 84.21%,
findings 2, converted 1. CSV header + 3 rows, asof in every
row, formula conductor escaped. Recording Omar3799's
DR7-3799 on 2027-02-09 expected 2 accounted 2 on the drills
screen moves the board: live 4, expected 21, accounted 18,
share 85.71%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_drill_board3363 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona3799 <b>Lead</b>"


class ConductorBoard3799Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3799", "Site B3799"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.drill("DR1-3799", "1", "2027-01-20", MONA, "10", "9")
        self.finding("DR1-3799", "Fix sign3799", convert=True)
        self.drill("DR2-3799", "2", "2027-02-01", MONA, "5", "5")
        self.finding("DR2-3799", "Paint line3799", convert=False)
        self.drill("DR3-3799", "1", "2027-02-05", MONA, "4", "4")
        self.post_ok(
            f"/drills/{self.drill_pk('DR3-3799')}",
            {
                "form": "withdraw",
                "reason": "duplicate3799",
                "actor": "Dina3799",
                "event_date": "2027-02-06",
            },
        )
        self.drill("DR4-3799", "1", "2027-02-15", MONA, "6", "6")
        self.drill("DR5-3799", "1", "2027-02-08", "Omar3799", "4", "2")
        self.drill("DR6-3799", "2", "2027-02-20", "Sara3799", "3", "3")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def drill(self, drill_id, site, day, by, expected, accounted) -> None:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site,
                "drill_date": day,
                "kind": "fire",
                "conducted_by": by,
                "scenario": "Scenario3799",
                "assembly_point": "Gate3799",
                "evacuation_seconds": "180",
                "expected_headcount": expected,
                "accounted_headcount": accounted,
                "cadence_days": "30",
                "notes": "",
            },
        )

    def drill_pk(self, drill_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def finding(self, drill_id: str, text: str, *, convert: bool) -> None:
        pk = self.drill_pk(drill_id)
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "finding",
                "finding": text,
                "owner": "Nadia3799",
                "due_date": "2027-03-01",
            },
        )
        if convert:
            conn = sqlite3.connect(self.db)
            finding_pk = conn.execute(
                "SELECT id FROM drill_findings WHERE drill_id=?", (pk,)
            ).fetchone()[0]
            conn.close()
            self.post_ok(
                f"/drills/{pk}",
                {
                    "form": "convert",
                    "finding_id": str(finding_pk),
                    "title": "Fix3799",
                    "owner": "Nadia3799",
                    "due_date": "2027-03-01",
                },
            )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/conductor-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Conductor board",
            "conductors: 3",
            "live drills: 3",
            "withdrawn: 1",
            "after as-of: 2",
            "expected: 19",
            "accounted: 16",
            "accounted share: 84.21%",
            "findings: 2",
            "converted: 1",
            "93.33%",
            "50.00%",
            "undefined",
            "&lt;b&gt;Lead&lt;/b&gt;",
            "DR2-3799",
            "9 days before",
            "no live drill by then",
            "/conductor-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/conductor-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3799", text)
        self.drill("DR7-3799", "1", "2027-02-09", "Omar3799", "2", "2")
        moved = self.board()
        self.assertIn("live drills: 4", moved)
        self.assertIn("expected: 21", moved)
        self.assertIn("accounted share: 85.71%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("accounted share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live drills:", bad)
        _status, _h, text = self.c.request("GET", "/conductor-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
