"""Action board counts a respelled overdue owner once.

Hand calculation first, as of 2027-02-10 at site A182000:
- Rail182000 owner "Mona 182000" due 2027-01-20 open overdue.
- Gate182000 owner "mona  182000" (lower case, double space)
  due 2027-02-01 open overdue.
- Ladder182000 owner Omar182000 due 2027-02-05 open overdue.
- Sign182000 owner Omar182000 due 2027-01-15 closed
  2027-01-14, on time.
Counted 4, open 3, overdue 3, closed 1, on time 1, closed
share 25.00%, oldest overdue due 2027-01-20. One owner
respelled is one owner: "Mona 182000 (2 overdue)" and
"Omar182000 (1 overdue)", and the respelled spelling never
appears. CSV: header + 1 site row, counted sums to 4,
owners_overdue "Mona 182000 (2); Omar182000 (1)". Recording
Paint182000 owner "MONA 182000" due 2027-02-09 moves the
board: counted 5, open 4, overdue 4, share 20.00%, and Mona
reads 3 overdue.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_action_board3568 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class ActionBoardRespelledWd182000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 5)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok("/sites", {"name": "Site A182000", **SITE})
        self.action("Rail182000", "Mona 182000", "2027-01-05", "2027-01-20")
        self.action("Sign182000", "Omar182000", "2027-01-06", "2027-01-15")
        self.close("Sign182000", "2027-01-14")
        self.action("Gate182000", "mona  182000", "2027-01-20", "2027-02-01")
        self.action("Ladder182000", "Omar182000", "2027-01-25", "2027-02-05")
        self.today = date(2027, 2, 10)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def action(self, title: str, owner: str, created: str, due: str) -> None:
        self.today = date.fromisoformat(created)
        self.post_ok(
            "/actions/new",
            {"title": title, "site_id": "1", "owner": owner, "due_date": due},
        )

    def close(self, title: str, closed: str) -> None:
        self.today = date.fromisoformat(closed)
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT id FROM actions WHERE title=?", (title,)).fetchone()
        conn.close()
        self.post_ok(
            f"/actions/{int(row[0])}",
            {
                "form": "close",
                "evidence_note": f"Done {title}",
                "verified_by": "Vera182000",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_owner_counted_once(self) -> None:
        body = self.get_ok(f"/action-board?asof={ASOF}")
        for needle in (
            "counted: 4",
            "open: 3",
            "overdue: 3",
            "closed: 1",
            "closed share: 25.00%",
            "Mona 182000 (2 overdue)",
            "Omar182000 (1 overdue)",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  182000", body)
        self.assertEqual(body.count("Mona 182000"), 1)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/action-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 4)
        self.assertEqual(rows[1][13], "Mona 182000 (2); Omar182000 (1)")

        # A third spelling from the screen moves the same owner.
        self.action("Paint182000", "MONA 182000", "2027-02-09", "2027-02-09")
        body = self.get_ok(f"/action-board?asof={ASOF}")
        for needle in (
            "counted: 5",
            "overdue: 4",
            "closed share: 20.00%",
            "Mona 182000 (3 overdue)",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
