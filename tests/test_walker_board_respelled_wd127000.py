"""Walker board: a respelled walker is one row, counts stand.

Hand calculation before running, as of 2027-02-10:
- "Mona 127000" walked W-A127000 at Site A127000 on
  2027-01-20, area "Yard 127000": finding F-A127000 closed,
  finding F-B127000 open due 2027-02-05 (overdue).
- The same walker respelled "mona  127000" walked W-B127000
  at Site B127000 on 2027-02-01, area "yard  127000":
  finding F-C127000 open due 2027-02-12.
- Omar127000 walked W-C127000 at Site A127000 on 2027-02-08,
  area Gate127000: one finding, closed.
Expected: walkers 2 (not 3), live walks 3, findings 4,
open 2, closed 2, overdue 1, closed share 50.00%. Mona's
one row (first spelling stands): 2 live walks, 3 findings,
2 open, 1 closed, 1 overdue, share 33.33%, 2 sites, 1 area
(the respelled yard is one area), latest W-B127000 on
2027-02-01, 9 days before, oldest open F-B127000 due
2027-02-05. Omar: 1 live walk, share 100.00%. CSV header +
2 rows, live walks sum 3, "Mona 127000" once. Closing
F-B127000 on the screen: open 1, closed 3, overdue 0,
closed share 75.00%, walkers still 2.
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


class WalkerBoardRespelledWd127000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A127000", "Site B127000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Walker Co127000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.walk("W-A127000", 1, "2027-01-20", "Mona 127000", "Yard 127000")
        self.finding("W-A127000", "F-A127000", "2027-01-27")
        self.close("W-A127000", "F-A127000", "2027-01-26")
        self.finding("W-A127000", "F-B127000", "2027-02-05")
        self.walk("W-B127000", 2, "2027-02-01", "mona  127000", "yard  127000")
        self.finding("W-B127000", "F-C127000", "2027-02-12")
        self.walk("W-C127000", 1, "2027-02-08", "Omar127000", "Gate127000")
        self.finding("W-C127000", "F-D127000", "2027-02-09")
        self.close("W-C127000", "F-D127000", "2027-02-09")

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
                "priority": "this week127000",
                "owner": "Foreman127000",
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
                "closed_by": "Lead127000",
                "closed_date": day,
                "evidence": f"Done {finding_id}",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/walker-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_walker_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "walkers: 2",
            "live walks: 3",
            "findings: 4",
            "open: 2",
            "closed: 2",
            "overdue: 1",
            "closed share: 50.00%",
            "2 live walks · 3 findings · 2 open · 1 closed · 1 overdue",
            "2 sites · 1 areas",
            "33.33%",
            "100.00%",
            "W-B127000",
            "9 days before",
            "oldest open F-B127000 due 2027-02-05",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 127000"), 1)
        self.assertNotIn("mona  127000", body)
        status, _h, text = self.c.request("GET", f"/walker-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual(text.count("Mona 127000"), 1)
        mona = next(r for r in rows[1:] if r[1] == "Mona 127000")
        self.assertEqual(
            mona[2:13], ["2", "3", "2", "1", "1", "0", "0", "0", "33.33%", "2", "1"]
        )
        self.close("W-A127000", "F-B127000", "2027-02-09")
        moved = self.board()
        self.assertIn("walkers: 2", moved)
        self.assertIn("open: 1", moved)
        self.assertIn("closed: 3", moved)
        self.assertIn("overdue: 0", moved)
        self.assertIn("closed share: 75.00%", moved)
