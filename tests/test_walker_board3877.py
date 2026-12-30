"""Walker board: safety walks per walker at a date.

Hand calculation first (README, Management safety walks:
29 CFR 1926.20(b)(2) frequent and regular inspections by
competent persons designated by the employers; no walk
frequency, severity scale, closing deadline, or walker quota
is assumed), as of 2027-02-10:
- =Mona3877 <b>lead</b>: W-A3877 site A 2027-01-20 with
  F-A3877-1 closed and F-A3877-2 open due 2027-02-05
  (overdue), W-B3877 site B 2027-02-01 with F-B3877-1 open
  due 2027-02-12, W-C3877 2027-02-03 withdrawn, W-D3877
  2027-02-15 after. Live walks 2, findings 3, open 2,
  closed 1, overdue 1, closed share 33.33%, sites 2,
  areas 2, latest W-B3877 2027-02-01, 9 days before,
  oldest open F-A3877-2 due 2027-02-05.
- Omar3877: W-E3877 site A 2027-02-08, two findings both
  closed. Live walks 1, findings 2, open 0, closed 2,
  share 100.00%, latest W-E3877, 2 days before.
- Sara3877: W-F3877 2027-02-20 only, after. Live walks 0,
  share undefined, no live walk by then.
Totals: walkers 3, live walks 3, findings 5, open 2,
closed 3, overdue 1, closed share 60.00%, withdrawn 1,
after as-of 2. CSV header + 3 rows, asof in every row,
formula walker escaped. Closing F-A3877-2 on the screen
moves the board: open 1, closed 4, overdue 0, share 80.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
MONA = "=Mona3877 <b>lead</b>"


class WalkerBoard3877Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3877", "Site B3877"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Walker Co3877",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.walk("W-A3877", 1, "2027-01-20", MONA, "North3877")
        self.finding("W-A3877", "F-A3877-1", "2027-01-27")
        self.close("W-A3877", "F-A3877-1", "2027-01-26")
        self.finding("W-A3877", "F-A3877-2", "2027-02-05")
        self.walk("W-B3877", 2, "2027-02-01", MONA, "Yard3877")
        self.finding("W-B3877", "F-B3877-1", "2027-02-12")
        self.walk("W-C3877", 1, "2027-02-03", MONA, "Store3877")
        self.post_ok(
            f"/safety-walk/{self.walk_pk('W-C3877')}",
            {
                "form": "withdraw",
                "reason": "duplicate walk3877",
                "actor": "Lead3877",
                "event_date": "2027-02-03",
            },
        )
        self.walk("W-D3877", 1, "2027-02-15", MONA, "North3877")
        self.walk("W-E3877", 1, "2027-02-08", "Omar3877", "Gate3877")
        self.finding("W-E3877", "F-E3877-1", "2027-02-09")
        self.close("W-E3877", "F-E3877-1", "2027-02-09")
        self.finding("W-E3877", "F-E3877-2", "2027-02-10")
        self.close("W-E3877", "F-E3877-2", "2027-02-10")
        self.walk("W-F3877", 2, "2027-02-20", "Sara3877", "Yard3877")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def walk_pk(self, walk_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM safety_walks WHERE walk_id='{walk_id}'")[0][0]
        )

    def walk(
        self, walk_id: str, site_id: int, day: str, walker: str, area: str
    ) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": walk_id,
                "site_id": str(site_id),
                "walk_date": day,
                "walked_by": walker,
                "area": area,
                "notes": "",
            },
        )

    def finding(self, walk_id: str, finding_id: str, due: str) -> None:
        self.post_ok(
            f"/safety-walk/{self.walk_pk(walk_id)}",
            {
                "form": "add_finding",
                "finding_id": finding_id,
                "location": f"Loc {finding_id}",
                "description": f"Seen {finding_id}",
                "priority": "this week3877",
                "owner": "Foreman3877",
                "action_agreed": f"Fix {finding_id}",
                "due_date": due,
            },
        )

    def close(self, walk_id: str, finding_id: str, day: str) -> None:
        pk = int(
            self.sql(f"SELECT id FROM safety_findings WHERE finding_id='{finding_id}'")[
                0
            ][0]
        )
        self.post_ok(
            f"/safety-walk/{self.walk_pk(walk_id)}/finding/{pk}",
            {
                "form": "close",
                "closed_by": "Lead3877",
                "closed_date": day,
                "evidence": f"Done {finding_id}",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/walker-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Walker board",
            "walkers: 3",
            "live walks: 3",
            "findings: 5",
            "open: 2",
            "closed: 3",
            "overdue: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "closed share: 60.00%",
            "33.33%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "W-B3877",
            "9 days",
            "F-A3877-2",
            "no live walk by then",
            "/walker-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/walker-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3877", text)
        self.close("W-A3877", "F-A3877-2", "2027-02-09")
        moved = self.board()
        self.assertIn("open: 1", moved)
        self.assertIn("closed: 4", moved)
        self.assertIn("overdue: 0", moved)
        self.assertIn("closed share: 80.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("closed share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live walks:", bad)
        _status, _h, text = self.c.request("GET", "/walker-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
