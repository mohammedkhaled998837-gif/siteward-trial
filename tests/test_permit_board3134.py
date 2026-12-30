"""Permit board for today, by manager-entered validity.

Hand calculation first (today 2027-01-11):
- PB-A hot_work open 2027-01-10 to 2027-01-12: active, 1 day left.
- PB-B electrical open 2027-01-01 to 2027-01-09:
  expired-unclosed, 2 days past its entered end.
- PB-C lifting open 2027-01-15 to 2027-01-16: not yet started,
  starts in 4 days.
- PB-D confined_space closed: finished.
- PB-E hot_work open 2027-01-11 to 2027-01-11: active, ends
  today, 0 days left.
Counts: active 2, expired-unclosed 1, not yet started 1,
finished 1. As of 2027-01-09: active 1, expired 0, not yet
started 3, finished 1. Closing PB-E on the permits screen moves
it: active 1, finished 2. CSV header + 5 rows.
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

ROWS = [
    (
        "PB-A",
        "hot_work",
        "Board Site",
        "Bay 1",
        "2027-01-10T08:00",
        "2027-01-12T17:00",
        "open",
    ),
    (
        "PB-B",
        "electrical",
        "Board Site",
        "=Bay 2",
        "2027-01-01T08:00",
        "2027-01-09T17:00",
        "open",
    ),
    (
        "PB-C",
        "lifting",
        "Other Site",
        "Yard",
        "2027-01-15T08:00",
        "2027-01-16T17:00",
        "open",
    ),
    (
        "PB-D",
        "confined_space",
        "Board Site",
        "Tank",
        "2027-01-04T08:00",
        "2027-01-05T17:00",
        "cancelled_retained",
    ),
    (
        "PB-E",
        "hot_work",
        "Other Site",
        "Roof",
        "2027-01-11T08:00",
        "2027-01-11T17:00",
        "open",
    ),
]


class PermitBoard3134Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")  # create the schema
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO permits(permit_id,type,site,location,starts_at,"
            "ends_at,state) VALUES(?,?,?,?,?,?,?)",
            ROWS,
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_today_asof_close_and_csv(self) -> None:
        body = self.get_ok("/permit-board")
        self.assertIn("Permit board", body)
        self.assertIn("2027-01-11", body)
        self.assertIn("Active today: 2", body)
        self.assertIn("expired-unclosed: 1", body)
        self.assertIn("not yet started: 1", body)
        self.assertIn("finished: 1", body)
        for needle in (
            "PB-A",
            "PB-B",
            "PB-C",
            "PB-D",
            "PB-E",
            "1 day left",
            "2 days past",
            "starts in 4 days",
            "ends today",
        ):
            self.assertIn(needle, body)
        # The manager-entered end is named as the validity basis;
        # no program validity is claimed.
        self.assertIn("entered end", body)

        earlier = self.get_ok("/permit-board?asof=2027-01-09")
        self.assertIn("Active today: 1", earlier)
        self.assertIn("expired-unclosed: 0", earlier)
        self.assertIn("not yet started: 3", earlier)
        self.assertIn("finished: 1", earlier)

        status, _h, text = self.c.request("GET", "/permit-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 5)
        by_id = {r["permit_id"]: r for r in rows}
        self.assertEqual(by_id["PB-A"]["board_state"], "active")
        self.assertEqual(by_id["PB-B"]["board_state"], "expired-unclosed")
        self.assertEqual(by_id["PB-C"]["board_state"], "not yet started")
        self.assertEqual(by_id["PB-D"]["board_state"], "finished")
        self.assertEqual(by_id["PB-E"]["board_state"], "active")
        self.assertTrue(by_id["PB-B"]["location"].startswith("'="))

        # Closing from the permits screen moves the board.
        conn = sqlite3.connect(self.db)
        pk: Any = conn.execute(
            "SELECT id FROM permits WHERE permit_id='PB-E'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/permits/{pk}/close",
            {"closed_at": "2027-01-11T16:00", "reason": "work done"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        after = self.get_ok("/permit-board")
        self.assertIn("Active today: 1", after)
        self.assertIn("finished: 2", after)


if __name__ == "__main__":
    unittest.main()
