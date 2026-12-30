"""Permit events board: finish events per type at a date.

Hand calculation first (README, Permits: closing or
cancelling on the permits screen records the finish event;
completing a confined-space permit records it as cancelled
and retained, 1926.1205(e)(1)/(f); no validity period or
event share is assumed).

Permits seeded open, finished on the permits screen:
- PE-A3741 electrical closed 2027-02-03T16:00.
- PE-B3741 lifting cancelled 2027-02-05T09:00.
- =PE-C3741 <x> electrical closed 2027-02-07T16:00.
- PE-D3741 electrical still open at the read.
Legacy rows: one undated event '=legacy3741 <x>' on PE-B3741,
and one 'closed' event dated 2027-02-12 on PE-D3741.

Read as of 2027-02-10: event types 3, events 3, permits
touched 3, after as-of 1, undated 1.
- closed 2 share 66.67%, cancelled 1 share 33.33%,
  =legacy3741 <x> 0, none by then, share 0.00%.
- Latest closed: =PE-C3741 <x> at 2027-02-07T16:00.
As of 2027-02-01: events 0, share undefined, after 4,
undated 1. CSV header + 3 rows, asof in every row, formula
cells escaped. Cancelling PE-D3741 on its screen at
2027-02-09 moves the board: events 4, cancelled 2,
share 50.00%.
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
ROWS = [
    (
        "PE-A3741",
        "electrical",
        "Board3741 Site",
        "Panel A",
        "2027-02-01T08:00",
        "2027-02-03T17:00",
        "open",
    ),
    (
        "PE-B3741",
        "lifting",
        "Board3741 Site",
        "Yard B",
        "2027-02-01T08:00",
        "2027-02-06T17:00",
        "open",
    ),
    (
        "=PE-C3741 <x>",
        "electrical",
        "Board3741 Site",
        "Panel C",
        "2027-02-02T08:00",
        "2027-02-08T17:00",
        "open",
    ),
    (
        "PE-D3741",
        "electrical",
        "Board3741 Site",
        "Panel D",
        "2027-02-02T08:00",
        "2027-02-09T17:00",
        "open",
    ),
]


class PermitEventsBoard3741Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.c.request("GET", "/")  # create the schema
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO permits(permit_id,type,site,location,starts_at,"
            "ends_at,state) VALUES(?,?,?,?,?,?,?)",
            ROWS,
        )
        conn.commit()
        conn.close()
        self.pk = {
            row[0]: int(row[1]) for row in self.sql("SELECT permit_id, id FROM permits")
        }
        self.post_ok(
            f"/permits/{self.pk['PE-A3741']}/close",
            {"closed_at": "2027-02-03T16:00", "reason": "Done3741"},
        )
        self.post_ok(
            f"/permits/{self.pk['PE-B3741']}/cancel",
            {"cancelled_at": "2027-02-05T09:00", "reason": "Wind3741"},
        )
        self.post_ok(
            f"/permits/{self.pk['=PE-C3741 <x>']}/close",
            {"closed_at": "2027-02-07T16:00", "reason": "Done3741"},
        )
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO permit_events(permit_id,event,at,note) VALUES(?,?,?,?)",
            [
                (self.pk["PE-B3741"], "=legacy3741 <x>", "", "legacy row"),
                (self.pk["PE-D3741"], "closed", "2027-02-12T16:00", "later"),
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

    def test_board_at_entered_date(self) -> None:
        body = self.get_ok(f"/permit-events-board?asof={ASOF}")
        self.assertIn("Permit events board", body)
        self.assertIn("event types: 3", body)
        self.assertIn("events: 3", body)
        self.assertIn("permits touched: 3", body)
        self.assertIn("after as-of: 1", body)
        self.assertIn("undated: 1", body)
        self.assertIn("2 events · 2 permits", body)
        self.assertIn("1 events · 1 permits", body)
        self.assertIn("66.67%", body)
        self.assertIn("33.33%", body)
        self.assertIn("0.00%", body)
        self.assertIn("none by then", body)
        self.assertIn("=PE-C3741 &lt;x&gt;", body)
        self.assertNotIn("=PE-C3741 <x>", body)
        self.assertIn("2027-02-07T16:00", body)
        self.assertIn("=legacy3741 &lt;x&gt;", body)

    def test_csv_and_edges_and_screen_move(self) -> None:
        status, _h, body = self.c.request(
            "GET", f"/permit-events-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        by_event = {r[1]: r for r in rows[1:]}
        self.assertEqual(by_event["closed"][2], "2")
        self.assertEqual(by_event["closed"][4], "66.67%")
        self.assertEqual(by_event["cancelled"][4], "33.33%")
        self.assertIn("'=legacy3741 <x>", body)
        self.assertIn("'=PE-C3741 <x>", body)

        early = self.get_ok("/permit-events-board?asof=2027-02-01")
        self.assertIn("events: 0", early)
        self.assertIn("undefined", early)
        self.assertIn("after as-of: 4", early)
        self.assertIn("undated: 1", early)

        plain = self.get_ok("/permit-events-board")
        self.assertIn("undefined", plain)
        status, _h, body = self.c.request("GET", "/permit-events-board.csv")
        self.assertIn("asof is empty", body)
        bad = self.get_ok("/permit-events-board?asof=2027-13-40")
        self.assertIn("not a valid", bad)
        self.assertNotIn("events: 3", bad)

        self.post_ok(
            f"/permits/{self.pk['PE-D3741']}/cancel",
            {"cancelled_at": "2027-02-09T09:00", "reason": "Paused3741"},
        )
        moved = self.get_ok(f"/permit-events-board?asof={ASOF}")
        self.assertIn("events: 4", moved)
        self.assertIn("2 events · 2 permits", moved)
        self.assertIn("50.00%", moved)


if __name__ == "__main__":
    unittest.main()
