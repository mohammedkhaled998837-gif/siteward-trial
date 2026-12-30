"""Exit recorder board: confined exits per recorder.

Hand calculation first (README, Confined-space entries: 1926
Subpart AA, permit duration may not exceed the time required
for the task 1926.1205, exit recorded with its time and who
recorded it; no recorder quota or within-window target is
assumed), as of 2027-02-10:
- =Mona3993 <b>lead</b>: CE-A1-3993 Site A Tank A exit
  2027-02-01, permit ends 2027-02-12, within window; CE-B1-3993
  Site B Tank B exit 2027-02-07, permit ends 2027-02-05, after
  permit end; CE-H-3993 exit 2027-01-25 then withdrawn. Live 2,
  within window 1, after permit end 1, withdrawn 1,
  within-window share 50.00%, sites 2, spaces 2, attendants 2,
  supervisors 2, entrants 3, latest CE-B1-3993 2027-02-07,
  3 days before.
- Karim3993: CE-D-3993 exit 2027-02-08 permit ends 2027-02-08
  within; CE-E-3993 exit 2027-02-09 ends 2027-02-20 within.
  Live 2, within 2, share 100.00%, latest 2027-02-09,
  1 day before.
- Sara3993: CE-F-3993 exit 2027-02-20 only, after as-of.
  Live 0, share undefined, no live exit by then.
Totals: exit recorders 3, live exits 4, within window 3,
after permit end 1, withdrawn 1, after as-of 1,
within-window share 75.00%. CSV header + 3 rows, asof in
every row, formula recorder escaped. Recording CE-G-3993 exit
by Sara3993 on the screen at 2027-02-10 (permit ended
2027-02-09) moves the board: live exits 5, after permit end 2,
within-window share 60.00%.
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

ASOF = "2027-02-10"
MONA = "=Mona3993 <b>lead</b>"


class ExitRecorderBoard3993Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.c.request("GET", "/")  # create the schema
        permits = [
            ("CS-A1-3993", "Site A3993", "2027-02-01", "2027-02-12"),
            ("CS-B1-3993", "Site B3993", "2027-02-03", "2027-02-05"),
            ("CS-H-3993", "Site A3993", "2027-01-20", "2027-01-26"),
            ("CS-D-3993", "Site A3993", "2027-02-08", "2027-02-08"),
            ("CS-E-3993", "Site B3993", "2027-02-09", "2027-02-20"),
            ("CS-F-3993", "Site B3993", "2027-02-20", "2027-02-20"),
            ("CS-G-3993", "Site A3993", "2027-02-09", "2027-02-09"),
        ]
        entries = [
            # entry, permit, space, entrants, attendant, supervisor,
            # entered, exited, exited_by, withdrawn
            (
                "CE-A1-3993",
                "CS-A1-3993",
                "Tank A3993",
                "W1-3993;W2-3993",
                "Att1-3993",
                "Sup1-3993",
                "2027-02-01 09:00",
                "2027-02-01 11:00",
                MONA,
                0,
            ),
            (
                "CE-H-3993",
                "CS-H-3993",
                "Tank A3993",
                "W6-3993",
                "Att1-3993",
                "Sup1-3993",
                "2027-01-25 09:00",
                "2027-01-25 11:00",
                MONA,
                1,
            ),
            (
                "CE-B1-3993",
                "CS-B1-3993",
                "Tank B3993",
                "W3-3993",
                "Att2-3993",
                "Sup2-3993",
                "2027-02-03 09:00",
                "2027-02-07 11:00",
                MONA,
                0,
            ),
            (
                "CE-D-3993",
                "CS-D-3993",
                "Tank A3993",
                "W4-3993",
                "Att1-3993",
                "Sup1-3993",
                "2027-02-08 09:00",
                "2027-02-08 11:00",
                "Karim3993",
                0,
            ),
            (
                "CE-E-3993",
                "CS-E-3993",
                "Tank B3993",
                "W5-3993",
                "Att2-3993",
                "Sup2-3993",
                "2027-02-09 09:00",
                "2027-02-09 11:00",
                "Karim3993",
                0,
            ),
            (
                "CE-F-3993",
                "CS-F-3993",
                "Tank B3993",
                "W7-3993",
                "Att2-3993",
                "Sup2-3993",
                "2027-02-20 09:00",
                "2027-02-20 11:00",
                "Sara3993",
                0,
            ),
            (
                "CE-G-3993",
                "CS-G-3993",
                "Tank A3993",
                "W8-3993",
                "Att1-3993",
                "Sup1-3993",
                "2027-02-09 09:00",
                "",
                "",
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
                    "Tank farm3993",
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
            by,
            wd,
        ) in entries:
            pk = conn.execute(
                "SELECT id FROM permits WHERE permit_id=?", (permit,)
            ).fetchone()[0]
            cur = conn.execute(
                "INSERT INTO confined_entries(entry_id,permit_pk,space,"
                "entrants,attendant,entry_supervisor,entered_at,exited_at,"
                "exited_by,rescue,withdrawn) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    entry_id,
                    pk,
                    space,
                    entrants,
                    att,
                    sup,
                    entered,
                    exited,
                    by,
                    "Rescue team3993, radio 3",
                    wd,
                ),
            )
            if entry_id == "CE-G-3993":
                self.g = int(cur.lastrowid)
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/exit-recorder-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Exit recorder board",
            "exit recorders: 3",
            "live exits: 4",
            "within window: 3",
            "after permit end: 1",
            "withdrawn: 1",
            "after as-of: 1",
            "within-window share: 75.00%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "CE-B1-3993",
            "3 days",
            "no live exit by then",
            "/exit-recorder-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/exit-recorder-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3993", text)
        self.post_ok(
            f"/confined-entries/{self.g}",
            {"form": "exit", "exited_at": "2027-02-10 11:00", "actor": "Sara3993"},
        )
        moved = self.board()
        self.assertIn("live exits: 5", moved)
        self.assertIn("after permit end: 2", moved)
        self.assertIn("within-window share: 60.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("within-window share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live exits:", bad)
        _status, _h, text = self.c.request("GET", "/exit-recorder-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
