"""Finding closer board: walk findings per closer as recorded.

Hand calculation first (README, Management safety walks:
1926.20(b)(2) frequent and regular inspections by competent
persons; that text sets no closing deadline, so each finding's
due date is entered on the walk and no closer quota or on-time
target is assumed), as of 2027-02-10:
- =Mona3971 <b>lead</b>: FA-3971 site A due 2027-02-03 closed
  2027-02-03 on time; FB-3971 site B due 2027-02-04 closed
  2027-02-06 late by 2 days; FC-3971 site A due 2027-02-08
  closed 2027-02-15, after as-of. Live 2, on time 1, late 1,
  share 50.00%, sites 2, owners 2, priorities 2, late days 2,
  latest FB-3971 closed 2027-02-06, 4 days before.
- Omar3971: FD-3971 site B due 2027-02-09 closed 2027-02-09
  on time; FG-3971 closed 2027-02-05 then withdrawn, apart.
  Live 1, share 100.00%, withdrawn 1, latest 1 day before.
- Sara3971: FE-3971 due 2027-02-20 closed 2027-02-20 only,
  after. Live 0, share undefined, no live closure.
Totals: closers 3, live closures 3, on time 2, late 1,
withdrawn 1, after as-of 2, on-time share 66.67%. CSV header
+ 3 rows, asof in every row, formula name escaped. Closing
FF-3971 (site A due 2027-02-09) on 2027-02-09 by Sara3971
from its screen moves the board: live 4, on time 3, share
75.00%, Sara live 1 at 100.00%.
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
from tests.test_plan_board3619 import SITE

ASOF = "2027-02-10"
MONA = "=Mona3971 <b>lead</b>"


class FindingCloserBoard3971Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3971", "Site B3971"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.walk("SW-A3971", "1", "2027-02-01")
        self.walk("SW-B3971", "2", "2027-02-02")
        self.finding("SW-A3971", "FA-3971", "2027-02-03", "OwnerA3971", "today3971")
        self.finding("SW-B3971", "FB-3971", "2027-02-04", "OwnerB3971", "this week3971")
        self.finding("SW-A3971", "FC-3971", "2027-02-08", "OwnerA3971", "today3971")
        self.finding("SW-B3971", "FD-3971", "2027-02-09", "OwnerB3971", "this week3971")
        self.finding("SW-A3971", "FE-3971", "2027-02-20", "OwnerA3971", "today3971")
        self.finding("SW-A3971", "FF-3971", "2027-02-09", "OwnerA3971", "today3971")
        self.finding("SW-A3971", "FG-3971", "2027-02-05", "OwnerA3971", "today3971")
        self.close("FA-3971", "2027-02-03", MONA)
        self.close("FB-3971", "2027-02-06", MONA)
        self.close("FC-3971", "2027-02-15", MONA)
        self.close("FD-3971", "2027-02-09", "Omar3971")
        self.close("FE-3971", "2027-02-20", "Sara3971")
        self.close("FG-3971", "2027-02-05", "Omar3971")
        walk_pk, finding_pk = self.pks("FG-3971")
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{finding_pk}",
            {
                "form": "withdraw",
                "reason": "Duplicate3971",
                "actor": "Manager3971",
                "event_date": "2027-02-07",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def walk(self, walk_id: str, site_id: str, walk_date: str) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": walk_id,
                "site_id": site_id,
                "walk_date": walk_date,
                "walked_by": "Manager3971",
                "area": "Whole site3971",
                "notes": "",
            },
        )

    def pks(self, finding_id: str) -> tuple[int, int]:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT walk_id, id FROM safety_findings WHERE finding_id=?",
            (finding_id,),
        ).fetchone()
        conn.close()
        assert row is not None, finding_id
        return int(row[0]), int(row[1])

    def finding(
        self, walk_id: str, finding_id: str, due: str, owner: str, priority: str
    ) -> None:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM safety_walks WHERE walk_id=?", (walk_id,)
        ).fetchone()
        conn.close()
        assert row is not None, walk_id
        self.post_ok(
            f"/safety-walk/{row[0]}",
            {
                "form": "add_finding",
                "finding_id": finding_id,
                "location": f"Loc {finding_id}",
                "description": f"Desc {finding_id}",
                "priority": priority,
                "owner": owner,
                "action_agreed": f"Fix {finding_id}",
                "due_date": due,
            },
        )

    def close(self, finding_id: str, closed: str, by: str) -> None:
        walk_pk, finding_pk = self.pks(finding_id)
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{finding_pk}",
            {
                "form": "close",
                "closed_by": by,
                "closed_date": closed,
                "evidence": f"Done {finding_id}",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/finding-closer-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Finding closer board",
            "closers: 3",
            "live closures: 3",
            "on time: 2",
            "late: 1",
            "withdrawn: 1",
            "after as-of: 2",
            "on-time share: 66.67%",
            (
                "2 live · 1 on time · 1 late · 2 late days · 0 withdrawn"
                " · 1 after as-of · 2 sites · 2 owners · 2 priorities"
            ),
            "50.00%",
            "FB-3971 closed 2027-02-06 due 2027-02-04, 4 days before",
            "100.00%",
            "FD-3971 closed 2027-02-09 due 2027-02-09, 1 days before",
            "undefined",
            "no live closure by then",
            "&lt;b&gt;lead&lt;/b&gt;",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>lead</b>", body)

        status, _h, text = self.c.request(
            "GET", f"/finding-closer-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        mona = [row for row in rows[1:] if "Mona3971" in row[1]]
        self.assertEqual(len(mona), 1)
        self.assertTrue(mona[0][1].startswith("'="), mona[0][1])

        # No as-of: share undefined, CSV refused by name; a bad
        # date is named with no counts.
        self.assertIn("on-time share: undefined", self.board(""))
        status, _h, text = self.c.request("GET", "/finding-closer-board.csv")
        self.assertIn("asof is empty", str(text))
        bad = self.board("?asof=10-02-2027")
        self.assertIn("not a valid YYYY-MM-DD date", bad)
        self.assertNotIn("closers:", bad)

        # Closing FF-3971 from its screen moves the board.
        self.close("FF-3971", "2027-02-09", "Sara3971")
        body = self.board()
        for needle in (
            "live closures: 4",
            "on time: 3",
            "on-time share: 75.00%",
            "FF-3971 closed 2027-02-09 due 2027-02-09, 1 days before",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
