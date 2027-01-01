"""Priority board counts a respelled wording once.

Hand calculation first (as of 2027-02-10):
- Walk A site A 2027-01-25: Rail168000 priority "Urgent 168000"
  due 2027-01-27 open (14 days overdue); Gate168000 same wording
  due 2027-02-01 closed 2027-01-30.
- Walk B site B 2027-02-01: Ladder168000 priority
  "urgent  168000" (lower case, double space) due 2027-02-05 open
  (5 days overdue); Sign168000 priority "Later168000" due
  2027-02-20 open.
One wording respelled is one priority, so priorities 2 not 3;
live 4, open 3, closed 1, overdue 2, closed share 25.00%.
Urgent 168000 row: 3 live, 2 open, 1 closed, 2 overdue,
33.33%, 2 sites, oldest open Rail168000 due 2027-01-27,
14 days overdue. CSV: header + 2 rows, live sums to 4, and
"Urgent 168000" appears once. Recording Paint168000 priority
"URGENT 168000" due 2027-02-09 on walk B moves the board:
live 5, open 4, closed 1, overdue 3, share 20.00%, priorities
still 2, Urgent row 4 live.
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
from tests.test_import_form_bugs import Client
from tests.test_walk_board3377 import SITE


class PriorityBoardRespelledWd168000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 15)))
        for name in ("Site A168000", "Site B168000"):
            self.post_ok("/sites", {"name": name, **SITE})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def walk(self, walk_id: str, site_id: str, walk_date: str) -> int:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": walk_id,
                "site_id": site_id,
                "walk_date": walk_date,
                "walked_by": "Manager168000",
                "area": "Whole site168000",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM safety_walks WHERE walk_id='{walk_id}'")[0][0]
        )

    def finding(
        self, walk_pk: int, fid: str, priority: str, due: str, desc: str
    ) -> int:
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": fid,
                "location": f"Loc {fid}",
                "description": desc,
                "priority": priority,
                "owner": "Owner168000",
                "action_agreed": f"Fix {fid}",
                "due_date": due,
            },
        )
        return int(
            self.sql(f"SELECT id FROM safety_findings WHERE finding_id='{fid}'")[0][0]
        )

    def test_respelled_priority_counts_once(self) -> None:
        w1 = self.walk("W1-168000", "1", "2027-01-25")
        self.finding(w1, "F1-168000", "Urgent 168000", "2027-01-27", "Rail168000")
        gate = self.finding(
            w1, "F2-168000", "Urgent 168000", "2027-02-01", "Gate168000"
        )
        self.post_ok(
            f"/safety-walk/{w1}/finding/{gate}",
            {
                "form": "close",
                "closed_by": "Manager168000",
                "closed_date": "2027-01-30",
                "evidence": "Done168000",
            },
        )
        w2 = self.walk("W2-168000", "2", "2027-02-01")
        self.finding(w2, "F3-168000", "urgent  168000", "2027-02-05", "Ladder168000")
        self.finding(w2, "F4-168000", "Later168000", "2027-02-20", "Sign168000")

        body = self.get_ok("/priority-board?asof=2027-02-10")
        for needle in (
            "priorities: 2",
            "live: 4",
            "open: 3",
            "closed: 1",
            "overdue: 2",
            "closed share: 25.00%",
            "Urgent 168000",
            "3 live · 2 open · 1 closed · 2 overdue · 2 sites",
            "33.33%",
            "Rail168000 due 2027-01-27, 14 days overdue",
            "Later168000",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Urgent 168000"), 1)

        status, _h, text = self.c.request("GET", "/priority-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 4)
        self.assertEqual(text.count("Urgent 168000"), 1)

        self.finding(w2, "F5-168000", "URGENT 168000", "2027-02-09", "Paint168000")
        body = self.get_ok("/priority-board?asof=2027-02-10")
        for needle in (
            "priorities: 2",
            "live: 5",
            "open: 4",
            "overdue: 3",
            "closed share: 20.00%",
            "4 live · 3 open · 1 closed · 3 overdue · 2 sites",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
