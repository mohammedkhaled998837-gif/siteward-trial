"""Inspection-plan board: plan occurrences per site at a date.

Hand calculation first (29 CFR 1926.20(b)(2) frequent and
regular inspections by competent persons; the entered plan
items set what is owed), as of 2027-02-10, February 2027
generated. 2027-02-01 is a Monday.
- Site A3619: weekly Mondays due 1/8/15/22 Feb — 1 Feb
  completed 1 Feb on time, 8 Feb open overdue, 15/22 upcoming;
  monthly anchored 10 Feb due today open. Counted (due by
  as-of) 3, completed 1 on time, open 2 (overdue 1, due today
  1), upcoming 2, completion 1/3 = 33.33%, oldest overdue
  2027-02-08, owner Ana3619 overdue.
- Site B3619: weekly Mondays — 1 Feb completed 3 Feb late,
  8 Feb missed, 15/22 upcoming. Counted 2, completed 1 late,
  missed 1, upcoming 2, completion 1/2 = 50.00%.
- Site C3619: no plan item, counted 0, completion undefined.
- Site =D3619: monthly anchored 5 Feb completed 5 Feb on
  time; monthly anchored 6 Feb cancelled with reason.
  Counted 2, completed 1, cancelled 1, completion
  1/(2-1) = 100.00%.
Totals: sites 4, with counted 3, without 1, counted 7,
completed 3 (on time 2, late 1), open 2, overdue 1, due
today 1, missed 1, cancelled 1, upcoming 4, completion
3/(7-1) = 50.00%.
CSV: header + 4 rows, asof in every row, formula site escaped.
Completing A's 8 Feb occurrence on 2027-02-10 from its screen
moves the board: completed 4, late 2, overdue 0, completion
4/6 = 66.67%.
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


class PlanBoard3619Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        app = SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10))
        self.c = Client(app)
        for name in ("Site A3619", "Site B3619", "Site C3619", "=D3619"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.item("1", "Weekly A3619", "weekly", "Ana3619", weekday="0")
        self.item("1", "Monthly A3619", "monthly", "Ana3619", anchor="2027-02-10")
        self.item("2", "Weekly B3619", "weekly", "Ben3619", weekday="0")
        self.item("4", "Monthly D3619", "monthly", "Eve3619", anchor="2027-02-05")
        self.item("4", "Cancel D3619", "monthly", "Eve3619", anchor="2027-02-06")
        self.post_ok("/plan/generate", {"month": "2027-02"})
        self.complete("Weekly A3619", "2027-02-01", "2027-02-01")
        self.complete("Weekly B3619", "2027-02-01", "2027-02-03")
        self.post_ok(
            f"/plan/occurrences/{self.occ('Weekly B3619', '2027-02-08')}/missed",
            {"reason": "Escalated3619"},
        )
        self.complete("Monthly D3619", "2027-02-05", "2027-02-05")
        self.post_ok(
            f"/plan/occurrences/{self.occ('Cancel D3619', '2027-02-06')}/cancel",
            {"reason": "Covered3619"},
        )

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
            {"completed_date": done, "completed_by": "Owner3619"},
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/plan-board?asof={ASOF}")
        self.assertIn("Plan board", body)
        for text in (
            "sites: 4",
            "with counted: 3",
            "without: 1",
            "counted: 7",
            "completed: 3",
            "on time: 2",
            "late: 1",
            "open: 2",
            "overdue: 1",
            "due today: 1",
            "missed: 1",
            "cancelled: 1",
            "upcoming: 4",
            "completion: 50.00%",
            "33.33%",
            "100.00%",
            "undefined",
            "Site C3619",
            "2027-02-08",
            "Ana3619",
        ):
            self.assertIn(text, body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/plan-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3619", flat)
        self.assertIn("33.33%", flat)
        self.assertIn("undefined", flat)

        self.complete("Weekly A3619", "2027-02-08", "2027-02-10")
        body = self.get_ok(f"/plan-board?asof={ASOF}")
        self.assertIn("completed: 4", body)
        self.assertIn("late: 2", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("completion: 66.67%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/plan-board")
        self.assertIn("Enter the as-of date", body)
        self.assertNotIn("overdue: 1", body)
        self.assertNotIn("100.00%", body)
        self.assertIn("undefined", body)
        body = self.get_ok("/plan-board.csv")
        self.assertIn("asof is empty", body)
        body = self.get_ok("/plan-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertIn("No counts are shown", body)
