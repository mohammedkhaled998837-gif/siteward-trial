"""JHA history board: revision-history events per type at a date.

Hand calculation first (README, Job hazard analyses: a signed
analysis is not edited; revising it starts a new draft revision
and the signed revision stays in the revision history; withdraw
and restore keep the history).

Through the JHA screens (today 2027-02-10, so step-added events
are dated 2027-02-10):
- =JHA3736 <x> prepared 2027-02-01, step, reviewed 2027-02-03,
  signed 2027-02-04, revised 2027-02-05, reviewed again
  2027-02-06 by Vera3736, signed again 2027-02-07: 7 events.
- JHA-B3736 prepared 2027-02-02, step, withdrawn 2027-02-08:
  3 events.
- JHA-C3736 prepared 2027-02-12: created after as-of.
- One legacy undated history row (event '=legacy3736 <x>'),
  inserted as an old row with no event date.

Read as of 2027-02-10: event types 7, events 10, analyses
touched 2, after as-of 1, undated 1.
- created 2, step added 2, reviewed 2, signed 2: share 20.00%
  each; revised 1 and withdrawn 1: 10.00% each;
  =legacy3736 <x> 0, none by then, share 0.00%.
- Latest reviewed: =JHA3736 <x> revision 2 by Vera3736 on
  2027-02-06.
As of 2027-01-31: events 0, share undefined, after 11,
undated 1. CSV header + 7 rows, asof in every row, formula
cells escaped. Restoring JHA-B3736 on its screen with event
date 2027-02-09 moves the board: events 11, restored 1,
share 9.09%.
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

ASOF = "2027-02-10"


class JhaHistoryBoard3736Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Step events are dated today, so the clock starts at the
        # as-of date and moves past JHA-C3736's prepared date
        # (2027-02-12, refused while after today, f3d1e62a) only
        # when that record is entered; no expected number moves.
        self.today = date(2027, 2, 10)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/settings",
            {"company_name": "Board3736 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Bay3736",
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
        a = self.jha("=JHA3736 <x>", "2027-02-01")
        self.step(a)
        self.post_ok(
            f"/jha/{a}",
            {
                "form": "review",
                "reviewer": "Vera3736",
                "review_date": "2027-02-03",
                "review_notes": "Walked",
            },
        )
        self.post_ok(
            f"/jha/{a}",
            {"form": "sign", "signer": "Ann3736", "sign_date": "2027-02-04"},
        )
        self.post_ok(
            f"/jha/{a}",
            {
                "form": "revise",
                "reason": "Guard changed3736",
                "revised_by": "Ann3736",
                "revised_date": "2027-02-05",
                "review_due_date": "2027-08-05",
            },
        )
        self.post_ok(
            f"/jha/{a}",
            {
                "form": "review",
                "reviewer": "Vera3736",
                "review_date": "2027-02-06",
                "review_notes": "Walked again",
            },
        )
        self.post_ok(
            f"/jha/{a}",
            {"form": "sign", "signer": "Ann3736", "sign_date": "2027-02-07"},
        )
        self.b = self.jha("JHA-B3736", "2027-02-02")
        self.step(self.b)
        self.post_ok(
            f"/jha/{self.b}",
            {
                "form": "withdraw",
                "reason": "Task paused3736",
                "actor": "Ann3736",
                "event_date": "2027-02-08",
            },
        )
        self.today = date(2027, 2, 13)
        self.jha("JHA-C3736", "2027-02-12")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO jha_history(jha_id, revision, event, actor,"
            " event_date, detail) VALUES(?,?,?,?,?,?)",
            (self.b, 1, "=legacy3736 <x>", "Old3736", "", "legacy row"),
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
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def jha(self, jha_id: str, prepared: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": "1",
                "task": f"Task {jha_id}",
                "location": "Bay3736",
                "prepared_by": "Ann3736",
                "prepared_date": prepared,
                "review_due_date": "2027-08-01",
            },
        )
        return int(
            self.sql(f"SELECT id FROM job_hazard_analyses WHERE jha_id='{jha_id}'")[0][
                0
            ]
        )

    def step(self, pk: int) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Isolate3736",
                "hazard": "Start-up3736",
                "control_kind": "engineering",
                "controls": "Lock3736",
                "responsible": "Ann3736",
            },
        )

    def test_board_at_entered_date(self) -> None:
        body = self.get_ok(f"/jha-history-board?asof={ASOF}")
        self.assertIn("JHA history board", body)
        self.assertIn("event types: 7", body)
        self.assertIn("events: 10", body)
        self.assertIn("analyses touched: 2", body)
        self.assertIn("after as-of: 1", body)
        self.assertIn("undated: 1", body)
        self.assertIn("2 events · 2 analyses", body)
        self.assertIn("1 events · 1 analyses", body)
        self.assertIn("20.00%", body)
        self.assertIn("10.00%", body)
        self.assertIn("0.00%", body)
        self.assertIn("none by then", body)
        self.assertIn("=JHA3736 &lt;x&gt;", body)
        self.assertNotIn("=JHA3736 <x>", body)
        self.assertIn("revision 2 by Vera3736 on 2027-02-06", body)
        self.assertIn("=legacy3736 &lt;x&gt;", body)

    def test_csv_and_edges_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/jha-history-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_event = {r[1]: r for r in rows[1:]}
        self.assertEqual(by_event["created"][2], "2")
        self.assertEqual(by_event["reviewed"][4], "20.00%")
        self.assertEqual(by_event["withdrawn"][4], "10.00%")
        self.assertIn("'=legacy3736 <x>", body)
        self.assertIn("'=JHA3736 <x>", body)

        early = self.get_ok("/jha-history-board?asof=2027-01-31")
        self.assertIn("events: 0", early)
        self.assertIn("undefined", early)
        self.assertIn("after as-of: 11", early)
        self.assertIn("undated: 1", early)

        plain = self.get_ok("/jha-history-board")
        self.assertIn("undefined", plain)
        status, _h, body = self.c.request("GET", "/jha-history-board.csv")
        self.assertIn("asof is empty", body)
        bad = self.get_ok("/jha-history-board?asof=2027-13-40")
        self.assertIn("not a valid", bad)
        self.assertNotIn("events: 10", bad)

        self.post_ok(
            f"/jha/{self.b}",
            {
                "form": "restore",
                "reason": "Task back3736",
                "actor": "Ann3736",
                "event_date": "2027-02-09",
            },
        )
        moved = self.get_ok(f"/jha-history-board?asof={ASOF}")
        self.assertIn("events: 11", moved)
        self.assertIn("restored", moved)
        self.assertIn("9.09%", moved)


if __name__ == "__main__":
    unittest.main()
