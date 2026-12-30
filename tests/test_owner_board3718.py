"""Owner board: corrective actions per named owner at a date.

Hand calculation first (README, Actions: owner, a named person,
and due date required; 1926.20(b)(2) sets no due period, so each
entered due date decides), as of 2027-02-10, all actions created
2027-02-10 on the screens:
- Nadia3718: site A due 2027-02-01 open (overdue, 9 days), site
  A due 2027-02-10 open (due today), site B due 2027-03-01
  closed 2027-02-10 (on time). Counted 3, open 2, overdue 1,
  due today 1, upcoming 0, closed 1, on time 1, late 0, closed
  share 33.33%, sites 2, oldest overdue the 2027-02-01 action.
- =Omar3718: site B due 2027-02-05 open (overdue), site B due
  2027-02-20 open (upcoming), site A due 2027-02-01 closed
  2027-02-10 (late), site A withdrawn apart. Counted 3, open 2,
  overdue 1, due today 0, upcoming 1, closed 1, on time 0,
  late 1, closed share 33.33%, sites 2, withdrawn 1.
- <Sara3718>: one withdrawn action only. Counted 0, closed
  share undefined, withdrawn 1.
Totals: owners 3, counted 6, open 4, overdue 2, due today 1,
upcoming 1, closed 2, on time 1, late 1, closed share 33.33%,
withdrawn 2, created after as-of 0. CSV header + 3 rows, asof
in every row, formula owner escaped. Closing Nadia's overdue
action on the action screen moves the board: counted 6, open
3, overdue 1, closed 3, closed share 50.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class OwnerBoard3718Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3718", "Site B3718"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.overdue = self.action("1", "Nadia3718", "Rail A3718", "2027-02-01")
        self.action("1", "Nadia3718", "Gate A3718", "2027-02-10")
        self.close(self.action("2", "Nadia3718", "Guard B3718", "2027-03-01"))
        self.action("2", "=Omar3718", "Ladder B3718", "2027-02-05")
        self.action("2", "=Omar3718", "Crane B3718", "2027-02-20")
        self.close(self.action("1", "=Omar3718", "Scaffold A3718", "2027-02-01"))
        self.withdraw(self.action("1", "=Omar3718", "Wrong A3718", "2027-02-15"))
        self.withdraw(self.action("2", "<Sara3718>", "Duplicate B3718", "2027-02-15"))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def last_id(self) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM actions").fetchone()
        conn.close()
        return int(row[0])

    def action(self, site_id: str, owner: str, title: str, due: str) -> int:
        self.post_ok(
            "/actions/new",
            {"title": title, "site_id": site_id, "owner": owner, "due_date": due},
        )
        return self.last_id()

    def close(self, action_id: int) -> None:
        self.post_ok(
            f"/actions/{action_id}",
            {"form": "close", "evidence_note": "done3718", "verified_by": "Vera3718"},
        )

    def withdraw(self, action_id: int) -> None:
        self.post_ok(f"/actions/{action_id}/withdraw", {"reason": "recorded3718"})

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/owner-board?asof={ASOF}")
        for needle in (
            "Owner board",
            "owners: 3",
            "counted actions: 6",
            "open: 4",
            "overdue: 2",
            "due today: 1",
            "upcoming: 1",
            "closed: 2",
            "on time: 1",
            "late: 1",
            "closed share: 33.33%",
            "withdrawn: 2",
            "created after as-of: 0",
            "Nadia3718",
            "&lt;Sara3718&gt;",
            "undefined",
            "Rail A3718",
            "9 days overdue",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/owner-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Omar3718", text)
        self.close(self.overdue)
        moved = self.get_ok(f"/owner-board?asof={ASOF}")
        self.assertIn("open: 3", moved)
        self.assertIn("overdue: 1", moved)
        self.assertIn("closed: 3", moved)
        self.assertIn("closed share: 50.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/owner-board")
        self.assertIn("no date is assumed", body)
        self.assertIn("closed share: undefined", body)
        bad = self.get_ok("/owner-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("counted actions:", bad)
        _status, _h, text = self.c.request("GET", "/owner-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
