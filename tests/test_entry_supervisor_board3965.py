"""Entry supervisor board: confined-space entries per supervisor.

Hand calculation first (README, Confined-space entries: 29 CFR
1926 Subpart AA, the entry supervisor signs before entry and
the permit duration may not exceed the time required for the
task, 1926.1205; no supervisor quota or closed-rate target is
assumed), as of 2027-02-10:
- =Mona3965 <b>lead</b>: CE-A1-3965 entered 2027-02-01, exit
  same day, closed; CE-B1-3965 entered 2027-02-03, permit ends
  2027-02-05, still open past permit end; CE-A2-3965 withdrawn;
  CE-A3-3965 entered 2027-02-15 after. Live 2, closed 1, open
  past permit end 1, closed share 50.00%, spaces 2, sites 2,
  attendants 2, entrants 3, rescue services 2, latest
  CE-B1-3965 open past permit end 7 days before, oldest open
  CE-B1-3965 waiting 7 days.
- Karim3965: CE-A4-3965 entered 2027-02-08 permit ends
  2027-02-20 inside now; CE-B2-3965 entered and exited
  2027-02-09 closed. Live 2, inside now 1, closed 1, share
  50.00%, latest CE-B2-3965 closed 1 day before, oldest open
  CE-A4-3965 waiting 2 days.
- Sara3965: CE-B3-3965 entered 2027-02-20 only, after. Live 0,
  share undefined, no live entry by then.
Totals: entry supervisors 3, live entries 4, inside now 1,
open past permit end 1, closed 2, closed share 50.00%,
withdrawn 1, after as-of 2. CSV header + 3 rows, asof in every
row, formula supervisor escaped. Recording CE-A4-3965 exit from
its entry screen moves the board: inside now 0, closed 3,
share 75.00%.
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
MONA = "=Mona3965 <b>lead</b>"


class EntrySupervisorBoard3965Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.c.request("GET", "/")  # create the schema
        permits = [
            ("CS-A1-3965", "Site A3965", "2027-02-01", "2027-02-12"),
            ("CS-B1-3965", "Site B3965", "2027-02-03", "2027-02-05"),
            ("CS-A2-3965", "Site A3965", "2027-01-20", "2027-01-20"),
            ("CS-A3-3965", "Site A3965", "2027-02-15", "2027-02-15"),
            ("CS-A4-3965", "Site A3965", "2027-02-08", "2027-02-20"),
            ("CS-B2-3965", "Site B3965", "2027-02-09", "2027-02-09"),
            ("CS-B3-3965", "Site B3965", "2027-02-20", "2027-02-20"),
        ]
        entries = [
            # entry, permit, space, entrants, attendant, supervisor,
            # entered, exited, rescue, withdrawn
            (
                "CE-A1-3965",
                "CS-A1-3965",
                "Tank A3965",
                "W1-3965;W2-3965",
                "Nadia3965",
                MONA,
                "2027-02-01 09:00",
                "2027-02-01 11:00",
                "Rescue A3965, radio 3",
                0,
            ),
            (
                "CE-B1-3965",
                "CS-B1-3965",
                "Tank B3965",
                "W3-3965",
                "Omar3965",
                MONA,
                "2027-02-03 09:00",
                "",
                "Rescue B3965, radio 4",
                0,
            ),
            (
                "CE-A2-3965",
                "CS-A2-3965",
                "Tank A3965",
                "W6-3965",
                "Nadia3965",
                MONA,
                "2027-01-20 09:00",
                "",
                "Rescue A3965, radio 3",
                1,
            ),
            (
                "CE-A3-3965",
                "CS-A3-3965",
                "Tank A3965",
                "W7-3965",
                "Nadia3965",
                MONA,
                "2027-02-15 09:00",
                "",
                "Rescue A3965, radio 3",
                0,
            ),
            (
                "CE-A4-3965",
                "CS-A4-3965",
                "Tank A3965",
                "W4-3965",
                "Nadia3965",
                "Karim3965",
                "2027-02-08 09:00",
                "",
                "Rescue A3965, radio 3",
                0,
            ),
            (
                "CE-B2-3965",
                "CS-B2-3965",
                "Tank B3965",
                "W5-3965",
                "Omar3965",
                "Karim3965",
                "2027-02-09 09:00",
                "2027-02-09 11:00",
                "Rescue B3965, radio 4",
                0,
            ),
            (
                "CE-B3-3965",
                "CS-B3-3965",
                "Tank B3965",
                "W8-3965",
                "Omar3965",
                "Sara3965",
                "2027-02-20 09:00",
                "",
                "Rescue B3965, radio 4",
                0,
            ),
        ]
        conn = sqlite3.connect(self.db)
        for permit_id, site, starts, ends in permits:
            conn.execute(
                "INSERT INTO permits(permit_id,type,site,location,starts_at,"
                "ends_at,state) VALUES(?,?,?,?,?,?,?)",
                (
                    permit_id,
                    "confined_space",
                    site,
                    "Tank farm3965",
                    f"{starts}T08:00",
                    f"{ends}T16:00",
                    "open",
                ),
            )
        for (
            entry_id,
            permit,
            space,
            entrants,
            att,
            sup,
            entered,
            exited,
            rescue,
            wd,
        ) in entries:
            pk = conn.execute(
                "SELECT id FROM permits WHERE permit_id=?", (permit,)
            ).fetchone()[0]
            cur = conn.execute(
                "INSERT INTO confined_entries(entry_id,permit_pk,space,"
                "entrants,attendant,entry_supervisor,entered_at,exited_at,"
                "rescue,withdrawn) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    entry_id,
                    pk,
                    space,
                    entrants,
                    att,
                    sup,
                    entered,
                    exited,
                    rescue,
                    wd,
                ),
            )
            if entry_id == "CE-A4-3965":
                self.a4 = int(cur.lastrowid)
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/entry-supervisor-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Entry supervisor board",
            "entry supervisors: 3",
            "live entries: 4",
            "inside now: 1",
            "open past permit end: 1",
            "closed: 2",
            "closed share: 50.00%",
            "withdrawn: 1",
            "after as-of: 2",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "CE-B1-3965",
            "7 days",
            "CE-B2-3965",
            "CE-A4-3965",
            "no live entry by then",
            "/entry-supervisor-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/entry-supervisor-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3965", text)
        self.post_ok(
            f"/confined-entries/{self.a4}",
            {
                "form": "exit",
                "exited_at": "2027-02-10 10:00",
                "actor": "Nadia3965",
            },
        )
        moved = self.board()
        self.assertIn("inside now: 0", moved)
        self.assertIn("closed: 3", moved)
        self.assertIn("closed share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("closed share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live entries:", bad)
        _status, _h, text = self.c.request("GET", "/entry-supervisor-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
