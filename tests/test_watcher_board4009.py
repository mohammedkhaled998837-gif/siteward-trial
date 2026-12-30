"""Watcher board: hot-work fire watches per watcher.

Hand calculation first (README, Hot-work fire watch: 29 CFR
1926.352 requires a fire watch for a sufficient period after
hot work and sets no number of minutes, so each watch period
is the minutes entered on its log; no watcher quota or
completed-rate target is assumed), as of 2027-02-10 12:00:
- =Mona4009 <b>lead</b>: HW-A1-4009 Site A work ended
  2027-02-10 09:00, 60 entered minutes, until 10:00,
  completed 10:05; HW-B1-4009 Site B ended 08:00, 45 minutes,
  until 08:45, no sign-off, overdue 195 minutes; HW-H-4009
  ended 2027-02-09 then withdrawn. Live 2, completed 1,
  watching 0, overdue 1, withdrawn 1, completed share
  50.00%, sites 2, permits 2, latest HW-A1-4009 180 minutes
  before, oldest overdue HW-B1-4009.
- Karim4009: HW-D-4009 ended 11:30, 60 minutes, until
  12:30, still watching; HW-E-4009 ended 2027-02-09 10:00,
  30 minutes, completed 10:40. Live 2, completed 1,
  watching 1, overdue 0, share 50.00%, latest HW-D-4009
  30 minutes before.
- Sara4009: HW-F-4009 work ends 2027-02-11 only, after
  as-of. Live 0, share undefined, no live watch by then.
Totals: watchers 3, live watches 4, completed 2, watching 1,
overdue 1, withdrawn 1, after as-of 1, completed share
50.00%. CSV header + 3 rows, as_of in every row, formula
watcher escaped. Signing HW-B1-4009 off on the screen at
12:00 moves the board: completed 3, overdue 0, completed
share 75.00%.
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

AS_OF = "2027-02-10T12:00"
MONA = "=Mona4009 <b>lead</b>"


class WatcherBoard4009Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.c.request("GET", "/")  # create the schema
        watches = [
            # permit, site, watcher, work ended, minutes,
            # completed at, completed by, withdrawn
            (
                "HW-A1-4009",
                "Site A4009",
                MONA,
                "2027-02-10 09:00",
                60,
                "2027-02-10 10:05",
                MONA,
                0,
            ),
            ("HW-B1-4009", "Site B4009", MONA, "2027-02-10 08:00", 45, "", "", 0),
            ("HW-H-4009", "Site A4009", MONA, "2027-02-09 09:00", 30, "", "", 1),
            ("HW-D-4009", "Site A4009", "Karim4009", "2027-02-10 11:30", 60, "", "", 0),
            (
                "HW-E-4009",
                "Site B4009",
                "Karim4009",
                "2027-02-09 10:00",
                30,
                "2027-02-09 10:40",
                "Karim4009",
                0,
            ),
            ("HW-F-4009", "Site B4009", "Sara4009", "2027-02-11 09:00", 30, "", "", 0),
        ]
        conn = sqlite3.connect(self.db)
        for permit_id, site, watcher, ended, minutes, done, by, wd in watches:
            cur = conn.execute(
                "INSERT INTO permits(permit_id,type,site,location,starts_at,"
                "ends_at,state) VALUES(?,?,?,?,?,?,?)",
                (
                    permit_id,
                    "hot_work",
                    site,
                    "Bay4009",
                    "2027-02-01T08:00",
                    "2027-02-28T16:00",
                    "open",
                ),
            )
            cur = conn.execute(
                "INSERT INTO fire_watches(permit_pk,watcher,work_ended_at,"
                "watch_minutes,completed_at,completed_by,withdrawn) "
                "VALUES(?,?,?,?,?,?,?)",
                (cur.lastrowid, watcher, ended, minutes, done, by, wd),
            )
            if permit_id == "HW-B1-4009":
                self.b1 = int(cur.lastrowid)
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def board(self, query: str = f"?as_of={AS_OF}") -> str:
        status, _h, body = self.c.request("GET", f"/watcher-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Watcher board",
            "watchers: 3",
            "live watches: 4",
            "completed: 2",
            "watching: 1",
            "overdue: 1",
            "withdrawn: 1",
            "after as-of: 1",
            "completed share: 50.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "HW-A1-4009",
            "180 minutes",
            "HW-B1-4009",
            "195 minutes overdue",
            "no live watch by then",
            "/watcher-board.csv?as_of=2027-02-10T12%3A00",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/watcher-board.csv?as_of={AS_OF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == "2027-02-10 12:00" for r in rows[1:]))
        self.assertIn("'=Mona4009", text)
        self.post_ok(
            f"/fire-watch/{self.b1}",
            {
                "form": "complete",
                "completed_at": "2027-02-10 12:00",
                "completed_by": "Sara4009",
            },
        )
        moved = self.board()
        self.assertIn("completed: 3", moved)
        self.assertIn("overdue: 0", moved)
        self.assertIn("completed share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no moment is assumed", body)
        self.assertIn("completed share: undefined", body)
        bad = self.board("?as_of=2027-13-40T12:00")
        self.assertIn("2027-13-40T12:00", bad)
        self.assertNotIn("live watches:", bad)
        _status, _h, text = self.c.request("GET", "/watcher-board.csv")
        self.assertIn("as_of is empty", text)


if __name__ == "__main__":
    unittest.main()
