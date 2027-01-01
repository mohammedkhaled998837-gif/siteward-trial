"""Plan board counts a respelled overdue owner once.

Hand calculation first, as of 2027-02-10, February 2027 generated
(2027-02-01 is a Monday):
- Alpha184000 weekly Mondays owner "Mona 184000": due 1/8/15/22
  Feb; 1 Feb completed 1 Feb on time, 8 Feb open overdue,
  15/22 upcoming.
- Alpha184000 monthly anchored 2027-02-03 owner "mona  184000"
  (respelled): due 3 Feb open overdue.
  Alpha counted 3, completed 1 on time, open 2, overdue 2,
  upcoming 2, completion 1/3 = 33.33%, oldest overdue
  2027-02-03 (7 days), owners overdue "Mona 184000 (2 overdue)"
  once, never two owners of 1 each.
- Beta184000 weekly Mondays owner Omar184000: 1 Feb completed on
  time, 8 Feb open overdue, 15/22 upcoming. Counted 2,
  completed 1, open 1, overdue 1, upcoming 2, completion 50.00%.
Totals: sites 2, counted 5, completed 2, on time 2, open 3,
overdue 3, upcoming 4, completion 2/5 = 40.00%.
CSV header + 2 rows, counted sums to 5, "Mona 184000 (2)" once,
respelled spelling absent.
Completing Alpha's 3 Feb occurrence on 2027-02-10 from its
screen: completed 3, late 1, overdue 2, completion 60.00%,
Mona down to (1 overdue).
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


class PlanBoardRespelledWd184000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Alpha184000", "Beta184000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.item("1", "Weekly Alpha184000", "weekly", "Mona 184000", weekday="0")
        self.item(
            "1", "Monthly Alpha184000", "monthly", "mona  184000", anchor="2027-02-03"
        )
        self.item("2", "Weekly Beta184000", "weekly", "Omar184000", weekday="0")
        self.post_ok("/plan/generate", {"month": "2027-02"})
        self.complete("Weekly Alpha184000", "2027-02-01", "2027-02-01")
        self.complete("Weekly Beta184000", "2027-02-01", "2027-02-01")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def item(
        self,
        site_id: str,
        title: str,
        kind: str,
        owner: str,
        weekday: str = "",
        anchor: str = "",
    ) -> None:
        self.post_ok(
            "/plan/items",
            {
                "site_id": site_id,
                "area": "Whole site",
                "title": title,
                "item_type": "general",
                "basis": "owner",
                "frequency_kind": kind,
                "weekday": weekday,
                "interval_days": "",
                "anchor_date": anchor,
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": owner,
                "competence_recorded": "yes",
                "active_from": "2027-02-01",
                "active_to": "2027-02-28",
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )

    def occ(self, title: str, due: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT o.id FROM plan_occurrences o JOIN plan_items i "
            "ON i.id=o.item_id WHERE i.title=? AND o.due_date=?",
            (title, due),
        ).fetchone()
        conn.close()
        assert row is not None, (title, due)
        return int(row[0])

    def complete(self, title: str, due: str, done: str) -> None:
        self.post_ok(
            f"/plan/occurrences/{self.occ(title, due)}/complete",
            {"completed_date": done, "completed_by": "Owner184000"},
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_overdue_owner_counted_once(self) -> None:
        body = self.get_ok(f"/plan-board?asof={ASOF}")
        for text in (
            "sites: 2",
            "counted: 5",
            "completed: 2",
            "on time: 2",
            "open: 3",
            "overdue: 3",
            "upcoming: 4",
            "completion: 40.00%",
            "33.33%",
            "50.00%",
            "2027-02-03",
            "oldest 7 days",
            "Mona 184000 (2 overdue)",
            "Omar184000 (1 overdue)",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Mona 184000"), 1)
        self.assertNotIn("mona  184000", body)
        text = self.get_ok(f"/plan-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 5)
        self.assertEqual(text.count("Mona 184000 (2)"), 1)
        self.assertNotIn("mona  184000", text)
        self.complete("Monthly Alpha184000", "2027-02-03", "2027-02-10")
        moved = self.get_ok(f"/plan-board?asof={ASOF}")
        for text in (
            "completed: 3",
            "late: 1",
            "overdue: 2",
            "completion: 60.00%",
            "Mona 184000 (1 overdue)",
        ):
            self.assertIn(text, moved)


if __name__ == "__main__":
    unittest.main()
