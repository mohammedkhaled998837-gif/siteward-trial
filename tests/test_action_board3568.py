"""Corrective-action board: actions per site at an entered date.

Hand calculation first (29 CFR 1926.20(b)(2) frequent and
regular inspections by competent persons; no federal due
period for a corrective action, so each action's entered due
date decides), as of 2027-02-10:
- Site A3568: A1 created 2027-01-05 due 2027-01-20 (Ana3568)
  open, overdue; A2 created 2027-01-06 due 2027-02-10 open,
  due today; A3 created 2027-01-07 due 2027-02-20 open,
  upcoming; A4 created 2027-01-08 due 2027-01-15 closed
  2027-01-14, closed on time; A5 created 2027-01-09 due
  2027-01-25 closed 2027-02-01, closed late; A6 created
  2027-02-20 is after the as-of date and enters no count;
  A7 created 2027-01-10 withdrawn, counted apart. Counted 5,
  open 3, overdue 1, due today 1, upcoming 1, closed 2, on
  time 1, late 1, closed share 2/5 = 40.00%, oldest overdue
  due 2027-01-20, withdrawn 1.
- Site B3568: B1 created 2027-02-01 due 2027-02-05 closed
  2027-02-15 — after the as-of date, so open and overdue
  then; B2 created 2027-02-02 due 2027-03-01 open, upcoming.
  Counted 2, open 2, overdue 1, upcoming 1, closed 0, share
  0.00%.
- Site C3568: no action, counted 0, share undefined.
- Site =D3568: D1 created 2027-01-10 due 2027-01-12 closed
  2027-01-12, on time. Counted 1, closed 1, share 100.00%.
Totals: sites 4, with actions 3, without 1, counted 8, open
5, overdue 2, due today 1, upcoming 2, closed 3, on time 2,
late 1, closed share 3/8 = 37.50%, withdrawn 1, created
after as-of 1.
CSV: header + 4 rows, asof in every row, formula site escaped.
Closing A1 on 2027-02-10 from its screen moves the board:
open 4, overdue 1, closed 4, late 2, share 50.00%.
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

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10"


class ActionBoard3568Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 5)
        app = SitewardApp(self.db, today_fn=lambda: self.today)
        self.c = Client(app)
        for name in ("Site A3568", "Site B3568", "Site C3568", "=D3568"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.action("Fix A1 3568", "1", "Ana3568", "2027-01-05", "2027-01-20")
        self.action("Fix A2 3568", "1", "Ben3568", "2027-01-06", "2027-02-10")
        self.action("Fix A3 3568", "1", "Ana3568", "2027-01-07", "2027-02-20")
        self.action("Fix A4 3568", "1", "Ben3568", "2027-01-08", "2027-01-15")
        self.action("Fix A5 3568", "1", "Ana3568", "2027-01-09", "2027-01-25")
        self.action("Fix A7 3568", "1", "Ben3568", "2027-01-10", "2027-01-30")
        self.action("Fix D1 3568", "4", "Eve3568", "2027-01-10", "2027-01-12")
        self.close("Fix D1 3568", "2027-01-12")
        self.close("Fix A4 3568", "2027-01-14")
        self.today = date(2027, 1, 16)
        self.post_ok(
            f"/actions/{self.pk('Fix A7 3568')}/withdraw",
            {"reason": "Duplicate3568"},
        )
        self.close("Fix A5 3568", "2027-02-01")
        self.action("Fix B1 3568", "2", "Dan3568", "2027-02-01", "2027-02-05")
        self.action("Fix B2 3568", "2", "Eve3568", "2027-02-02", "2027-03-01")
        self.close("Fix B1 3568", "2027-02-15")
        self.action("Fix A6 3568", "1", "Ana3568", "2027-02-20", "2027-03-01")
        self.today = date(2027, 2, 10)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def action(
        self, title: str, site_id: str, owner: str, created: str, due: str
    ) -> None:
        self.today = date.fromisoformat(created)
        self.post_ok(
            "/actions/new",
            {"title": title, "site_id": site_id, "owner": owner, "due_date": due},
        )

    def close(self, title: str, closed: str) -> None:
        self.today = date.fromisoformat(closed)
        self.post_ok(
            f"/actions/{self.pk(title)}",
            {
                "form": "close",
                "evidence_note": f"Done {title}",
                "verified_by": "Vera3568",
            },
        )

    def pk(self, title: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT id FROM actions WHERE title=?", (title,)).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/action-board?asof={ASOF}")
        self.assertIn("Action board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("with actions: 3", body)
        self.assertIn("without: 1", body)
        self.assertIn("counted: 8", body)
        self.assertIn("open: 5", body)
        self.assertIn("overdue: 2", body)
        self.assertIn("due today: 1", body)
        self.assertIn("upcoming: 2", body)
        self.assertIn("closed: 3", body)
        self.assertIn("on time: 2", body)
        self.assertIn("late: 1", body)
        self.assertIn("closed share: 37.50%", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("created after as-of: 1", body)
        self.assertIn("40.00%", body)
        self.assertIn("0.00%", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3568", body)
        self.assertIn("2027-01-20", body)
        self.assertIn("Ana3568", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/action-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3568", flat)
        self.assertIn("40.00%", flat)
        self.assertIn("undefined", flat)

        self.close("Fix A1 3568", "2027-02-10")
        body = self.get_ok(f"/action-board?asof={ASOF}")
        self.assertIn("open: 4", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("closed: 4", body)
        self.assertIn("late: 2", body)
        self.assertIn("closed share: 50.00%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/action-board")
        self.assertIn("Enter the as-of date", body)
        self.assertNotIn("overdue: 2", body)
        # No date read yet: no closed share is shown.
        self.assertNotIn("100.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/action-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/action-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertIn("No counts are shown", body)
