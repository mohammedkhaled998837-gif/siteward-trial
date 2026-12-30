"""Action history board: corrective-action events per type at a date.

Hand calculation first (README, near misses & hazards: a report
converts to a corrective action; the action screens record its
assigned/closed/reopened/withdrawn/restored history).

Action screens date history events on the day they happen, so
the board is read as of today (the real calendar day):
- =Fix3745 <x> assigned, closed (verified by Vera3745), then
  reopened: 3 events today.
- Rail3745 assigned today: 1 event. One older closed event for
  Rail3745 is already on its history dated five days ago, one
  verified event is dated five days ahead, and one legacy
  undated row (event '=legacy3745 <x>') has no event date.

Read as of today: event types 5, events 5, actions touched 2,
after as-of 1, undated 1.
- assigned 2 and closed 2: share 40.00% each; reopened 1:
  20.00%; verified 0 and =legacy3745 <x> 0, none by then,
  share 0.00%.
- Latest closed: =Fix3745 <x>, verified by Vera3745, today.
- Latest assigned: Rail3745 (recorded after =Fix3745 <x>).
Six days ago: events 0, share undefined, after 6, undated 1.
CSV header + 5 rows, asof in every row, formula cells escaped.
Closing Rail3745 on its screen moves the board: events 6,
closed 3, share 50.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

TODAY = date.today()
ASOF = TODAY.isoformat()


class ActionHistoryBoard3745Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: TODAY))
        self.post_ok(
            "/settings",
            {"company_name": "Board3745 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Bay3745",
                "street_address": "1 Bay Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.a = self.action("=Fix3745 <x>")
        self.post_ok(
            f"/actions/{self.a}",
            {
                "form": "close",
                "evidence_note": "Guard refitted3745",
                "verified_by": "Vera3745",
            },
        )
        self.post_ok(
            f"/actions/{self.a}",
            {"form": "reopen", "reason": "Guard loose again3745"},
        )
        self.b = self.action("Rail3745")
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO action_history(action_id, event_date, event,"
            " detail) VALUES(?,?,?,?)",
            [
                (
                    self.b,
                    (TODAY - timedelta(days=5)).isoformat(),
                    "closed",
                    "Verified by Old3745. Rail fitted3745",
                ),
                (
                    self.b,
                    (TODAY + timedelta(days=5)).isoformat(),
                    "verified",
                    "Checked3745",
                ),
                (self.b, "", "=legacy3745 <x>", "legacy row"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def action(self, title: str) -> int:
        self.post_ok(
            "/actions/new",
            {
                "title": title,
                "site_id": "1",
                "owner": "Ann3745",
                "due_date": (TODAY + timedelta(days=10)).isoformat(),
            },
        )
        return int(self.sql("SELECT MAX(id) FROM actions")[0][0])

    def test_board_at_entered_date(self) -> None:
        body = self.get_ok(f"/action-history-board?asof={ASOF}")
        self.assertIn("Action history board", body)
        self.assertIn("event types: 5", body)
        self.assertIn("events: 5", body)
        self.assertIn("actions touched: 2", body)
        self.assertIn("after as-of: 1", body)
        self.assertIn("undated: 1", body)
        self.assertIn("2 events · 2 actions", body)
        self.assertIn("1 events · 1 actions", body)
        self.assertIn("40.00%", body)
        self.assertIn("20.00%", body)
        self.assertIn("0.00%", body)
        self.assertIn("none by then", body)
        self.assertIn("=Fix3745 &lt;x&gt;", body)
        self.assertNotIn("=Fix3745 <x>", body)
        self.assertIn("Verified by Vera3745", body)
        self.assertIn("Rail3745", body)
        self.assertIn("=legacy3745 &lt;x&gt;", body)

    def test_csv_and_edges_and_screen_move(self) -> None:
        status, _h, body = self.c.request(
            "GET", f"/action-history-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_event = {r[1]: r for r in rows[1:]}
        self.assertEqual(by_event["assigned"][2], "2")
        self.assertEqual(by_event["closed"][4], "40.00%")
        self.assertEqual(by_event["reopened"][4], "20.00%")
        self.assertIn("'=legacy3745 <x>", body)
        self.assertIn("'=Fix3745 <x>", body)

        early_day = (TODAY - timedelta(days=6)).isoformat()
        early = self.get_ok(f"/action-history-board?asof={early_day}")
        self.assertIn("events: 0", early)
        self.assertIn("undefined", early)
        self.assertIn("after as-of: 6", early)
        self.assertIn("undated: 1", early)

        plain = self.get_ok("/action-history-board")
        self.assertIn("undefined", plain)
        status, _h, body = self.c.request("GET", "/action-history-board.csv")
        self.assertIn("asof is empty", body)
        bad = self.get_ok("/action-history-board?asof=2027-13-40")
        self.assertIn("not a valid", bad)
        self.assertNotIn("events: 5", bad)

        self.post_ok(
            f"/actions/{self.b}",
            {
                "form": "close",
                "evidence_note": "Rail fitted3745",
                "verified_by": "Vera3745",
            },
        )
        moved = self.get_ok(f"/action-history-board?asof={ASOF}")
        self.assertIn("events: 6", moved)
        self.assertIn("50.00%", moved)


if __name__ == "__main__":
    unittest.main()
