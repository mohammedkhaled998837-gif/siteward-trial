"""Priority board: safety-walk findings per priority wording.

Hand calculation first (as of 2027-02-10; README Management
safety walks, 1926.20(b)(2): priority wording is the site's own,
no scale assumed, labels read exactly as recorded):
- Walk W1 site A 2027-01-25: F1 "=today3766" Rail3766 <x> due
  2027-01-27 open (14 days overdue); F2 "=today3766" due
  2027-02-01 closed 2027-01-30; F3 "this week3766" due
  2027-02-20 open.
- Walk W2 site B 2027-02-01: F4 "=today3766" due 2027-02-05
  open (5 days overdue); F5 "this week3766" Aisle3766 due
  2027-02-09 closed 2027-02-12, after the as-of, so open then
  (1 day overdue); F6 "later3766" withdrawn finding (apart).
- Walk W3 site A 2027-02-15 (after as-of): F7 "future3766".
- Withdrawn walk W4 site B 2027-01-20: F8 "gone3766".
Priorities 5; live 5, open 4, closed 1, overdue 3, closed
share 20.00%; withdrawn walks 1, withdrawn findings 1, walks
after as-of 1. =today3766: live 3, open 2, closed 1, overdue 2,
33.33%, sites 2, oldest open Rail3766 due 2027-01-27, 14 days
overdue. this week3766: live 2, open 2, closed 0, overdue 1,
0.00%, sites 2, oldest open Aisle3766 due 2027-02-09, 1 day
overdue. later/future/gone3766: live 0, share undefined, none
by then. Early as-of 2027-01-24: live 0, share undefined.
Closing F1 on the safety-walk screen (2027-02-10): open 3,
closed 2, overdue 2, share 40.00%, =today3766 66.67%.
CSV: header + 5 rows, as-of in every row, '=today3766 escaped.
No as-of: share undefined, CSV refused naming asof; bad date
named, no counts.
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


class PriorityBoard3766Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 15)))
        for name in ("Site A3766", "Site B3766"):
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
                "walked_by": "Manager3766",
                "area": "Whole site3766",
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
                "owner": "Owner3766",
                "action_agreed": f"Fix {fid}",
                "due_date": due,
            },
        )
        return int(
            self.sql(f"SELECT id FROM safety_findings WHERE finding_id='{fid}'")[0][0]
        )

    def close(self, walk_pk: int, fid_pk: int, closed_date: str) -> None:
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{fid_pk}",
            {
                "form": "close",
                "closed_by": "Manager3766",
                "closed_date": closed_date,
                "evidence": "Done3766",
            },
        )

    def seed(self) -> tuple[int, int]:
        w1 = self.walk("W1-3766", "1", "2027-01-25")
        f1 = self.finding(w1, "F1-3766", "=today3766", "2027-01-27", "Rail3766 <x>")
        self.close(
            w1,
            self.finding(w1, "F2-3766", "=today3766", "2027-02-01", "Gate3766"),
            "2027-01-30",
        )
        self.finding(w1, "F3-3766", "this week3766", "2027-02-20", "Sign3766")
        w2 = self.walk("W2-3766", "2", "2027-02-01")
        self.finding(w2, "F4-3766", "=today3766", "2027-02-05", "Ladder3766")
        self.close(
            w2,
            self.finding(w2, "F5-3766", "this week3766", "2027-02-09", "Aisle3766"),
            "2027-02-12",
        )
        f6 = self.finding(w2, "F6-3766", "later3766", "2027-02-20", "Paint3766")
        self.post_ok(
            f"/safety-walk/{w2}/finding/{f6}",
            {
                "form": "withdraw",
                "reason": "Duplicate3766",
                "actor": "Manager3766",
                "event_date": "2027-02-02",
            },
        )
        w3 = self.walk("W3-3766", "1", "2027-02-15")
        self.finding(w3, "F7-3766", "future3766", "2027-02-20", "Later3766")
        w4 = self.walk("W4-3766", "2", "2027-01-20")
        self.finding(w4, "F8-3766", "gone3766", "2027-01-25", "Gone3766")
        self.post_ok(
            f"/safety-walk/{w4}",
            {
                "form": "withdraw",
                "reason": "Wrong site3766",
                "actor": "Manager3766",
                "event_date": "2027-01-20",
            },
        )
        return w1, f1

    def test_priority_board(self) -> None:
        w1, f1 = self.seed()
        body = self.get_ok("/priority-board?asof=2027-02-10")
        for needle in (
            "Priority board",
            "priorities: 5",
            "live: 5",
            "open: 4",
            "closed: 1",
            "overdue: 3",
            "closed share: 20.00%",
            "withdrawn walks: 1",
            "withdrawn findings: 1",
            "walks after as-of: 1",
            "=today3766",
            "3 live · 2 open · 1 closed · 2 overdue · 2 sites",
            "33.33%",
            "Rail3766 &lt;x&gt;",
            "due 2027-01-27, 14 days overdue",
            "this week3766",
            "2 live · 2 open · 0 closed · 1 overdue · 2 sites",
            "0.00%",
            "Aisle3766",
            "due 2027-02-09, 1 day overdue",
            "later3766",
            "future3766",
            "gone3766",
            "none by then",
            "undefined",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Rail3766 <x>", body)
        self.assertEqual(body.count("Priority board</a>"), 1)

        early = self.get_ok("/priority-board?asof=2027-01-24")
        self.assertIn("live: 0", early)
        self.assertIn("closed share: undefined", early)

        status, _h, text = self.c.request("GET", "/priority-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == "2027-02-10" for r in rows[1:]))
        by_priority = {r[1]: r for r in rows[1:]}
        self.assertIn("'=today3766", by_priority)
        today = by_priority["'=today3766"]
        self.assertEqual(today[2:8], ["3", "2", "1", "2", "33.33%", "2"])
        self.assertEqual(by_priority["later3766"][6], "undefined")

        no_asof = self.get_ok("/priority-board")
        self.assertIn("closed share: undefined", no_asof)
        refused = self.get_ok("/priority-board.csv")
        self.assertIn("asof is empty", refused)
        bad = self.get_ok("/priority-board?asof=not-a-date")
        self.assertIn("not-a-date", bad)
        self.assertNotIn("live: 5", bad)

        self.close(w1, f1, "2027-02-10")
        body = self.get_ok("/priority-board?asof=2027-02-10")
        self.assertIn("open: 3", body)
        self.assertIn("closed: 2", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("closed share: 40.00%", body)
        self.assertIn("66.67%", body)


if __name__ == "__main__":
    unittest.main()
