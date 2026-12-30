"""Confined-space entry board over the existing entry log.

Hand calculation first (today 2027-03-10):
- CB-1 permit ends 2027-03-10, entrants A;B, attendant Att1,
  open: inside now, ends today.
- CB-2 permit ends 2027-03-12, entrant C, attendant Att1,
  open: inside now.
- CB-3 permit ends 2027-03-08, entrants D;E, attendant Att2,
  open: open past permit end, 2 days past.
- CB-4 entrant F, exit recorded: closed.
- CB-5 entrant G, withdrawn.
People inside now 5 (2+1+2), open entries 3, inside now 2,
open past permit end 1, closed 1, withdrawn 1, attendants on
duty 2, spaces occupied 3. As of 2027-03-08 CB-3 ends that
day: inside now 3, past 0, people 5. Exit CB-1 from its entry
screen: people 3, open 2, closed 2. CSV header + 5 rows.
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

PERMITS = [
    ("CP-1", "2027-03-10T08:00", "2027-03-10T16:00"),
    ("CP-2", "2027-03-10T08:00", "2027-03-12T16:00"),
    ("CP-3", "2027-03-08T08:00", "2027-03-08T16:00"),
    ("CP-4", "2027-03-09T08:00", "2027-03-09T16:00"),
    ("CP-5", "2027-03-09T08:00", "2027-03-09T16:00"),
]

ENTRIES = [
    # entry_id, permit, space, entrants, attendant, entered, exited, withdrawn
    ("CB-1", "CP-1", "Tank 1", "A;B", "Att1", "2027-03-10 09:00", "", 0),
    ("CB-2", "CP-2", "Tank 2", "C", "Att1", "2027-03-10 09:30", "", 0),
    ("CB-3", "CP-3", "=Tank 3", "D;E", "Att2", "2027-03-08 09:00", "", 0),
    (
        "CB-4",
        "CP-4",
        "Tank 4",
        "F",
        "Att3",
        "2027-03-09 09:00",
        "2027-03-09 11:00",
        0,
    ),
    ("CB-5", "CP-5", "Tank 5", "G", "Att4", "2027-03-09 09:00", "", 1),
]


class ConfinedBoard3246Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.c.request("GET", "/")  # create the schema
        conn = sqlite3.connect(self.db)
        for permit_id, starts, ends in PERMITS:
            conn.execute(
                "INSERT INTO permits(permit_id,type,site,location,starts_at,"
                "ends_at,state) VALUES(?,?,?,?,?,?,?)",
                (
                    permit_id,
                    "confined_space",
                    "Board Site",
                    "Tank farm",
                    starts,
                    ends,
                    "open",
                ),
            )
        for entry_id, permit, space, entrants, att, entered, exited, wd in ENTRIES:
            pk = conn.execute(
                "SELECT id FROM permits WHERE permit_id=?", (permit,)
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO confined_entries(entry_id,permit_pk,space,entrants,"
                "attendant,entry_supervisor,entered_at,exited_at,rescue,"
                "withdrawn) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    entry_id,
                    pk,
                    space,
                    entrants,
                    att,
                    "Sup1",
                    entered,
                    exited,
                    "Rescue team, radio 3",
                    wd,
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_today_asof_exit_and_csv(self) -> None:
        body = self.get_ok("/confined-board")
        self.assertIn("Confined-space entry board", body)
        self.assertIn("2027-03-10", body)
        self.assertIn("People inside now: 5", body)
        self.assertIn("open entries: 3", body)
        self.assertIn("inside now: 2", body)
        self.assertIn("open past permit end: 1", body)
        self.assertIn("closed: 1", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("attendants on duty: 2", body)
        self.assertIn("spaces occupied: 3", body)
        for needle in (
            "CB-1",
            "CB-2",
            "CB-3",
            "CB-4",
            "CB-5",
            "ends today",
            "2 days past its entered permit end",
            "never auto-exited",
        ):
            self.assertIn(needle, body)

        earlier = self.get_ok("/confined-board?asof=2027-03-08")
        self.assertIn("inside now: 3", earlier)
        self.assertIn("open past permit end: 0", earlier)
        self.assertIn("People inside now: 5", earlier)

        status, _h, text = self.c.request("GET", "/confined-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 5)
        by_id = {r["entry_id"]: r for r in rows}
        self.assertEqual(by_id["CB-1"]["board_state"], "inside now")
        self.assertEqual(by_id["CB-2"]["board_state"], "inside now")
        self.assertEqual(by_id["CB-3"]["board_state"], "open past permit end")
        self.assertEqual(by_id["CB-4"]["board_state"], "closed")
        self.assertEqual(by_id["CB-5"]["board_state"], "withdrawn")
        self.assertEqual(by_id["CB-1"]["entrant_count"], "2")
        self.assertEqual(by_id["CB-3"]["entrant_count"], "2")
        self.assertTrue(by_id["CB-3"]["space"].startswith("'="))

        # Recording the exit on the entry screen moves the board.
        conn = sqlite3.connect(self.db)
        pk: Any = conn.execute(
            "SELECT id FROM confined_entries WHERE entry_id='CB-1'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-03-10 12:00", "actor": "Att1"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        after = self.get_ok("/confined-board")
        self.assertIn("People inside now: 3", after)
        self.assertIn("open entries: 2", after)
        self.assertIn("closed: 2", after)


if __name__ == "__main__":
    unittest.main()
