"""Lock owner board: locks/tags per lock owner at a moment.

Hand calculation first (README, Lockout/tagout: 29 CFR
1926.417 tags identify the equipment or circuits being worked
on, 1910.147 defines the authorized employee who applies the
lock; neither sets a lock duration or release target, so none
is assumed and the owner wording is read as recorded), as of
2027-02-10 12:00:
- "=Mona3847 <b>lead</b>": LO-A3847 site A applied
  2027-02-09 09:00 still locked (age 1620 minutes);
  LO-B3847 site B applied 2027-02-10 08:00 released 10:00;
  LO-C3847 site A applied 2027-02-10 11:00 still (60 minutes).
  Live 3, still 2, released 1, released share 33.33%,
  equipment 3, sites 2, oldest LO-A3847 PumpA3847, 1620
  minutes.
- Omar3847: LO-D3847 applied 2027-02-10 09:00 released
  11:30; LO-E3847 applied 2027-02-08 09:00 released
  2027-02-09 09:00, both site A. Live 2, still 0, released 2,
  share 100.00%, equipment 2, sites 1, nothing still locked.
- Sara3847: LO-F3847 applied 2027-02-11 09:00, after the
  moment, apart. Live 0, share undefined.
- Gone3847: LO-G3847 applied 2027-02-09 10:00, withdrawn,
  apart. Live 0, share undefined.
Totals: owners 4, live 5, still locked 2, released 3,
released share 60.00%, withdrawn 1, after the moment 1. CSV
header + 4 rows, as_of in every row, formula owner escaped.
Releasing LO-A3847 on the register screen at 2027-02-10
11:30 moves the board: still 1, released 4, share 80.00%;
Mona still 1, released 2, share 66.67%, oldest LO-C3847,
60 minutes.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

AS_OF = "2027-02-10 12:00"
MONA = "=Mona3847 <b>lead</b>"


class LockOwnerBoard3847Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Today is the latest applied day; the board is still read
        # as of 2027-02-10 12:00, and a lock applied after today
        # is refused, so Sara3847's lock cannot be entered earlier.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 11)))
        for name in ("Site A3847", "Site B3847"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.lock_a = self.lock("LO-A3847", "1", "PumpA3847", MONA, "2027-02-09 09:00")
        lock_b = self.lock("LO-B3847", "2", "PumpB3847", MONA, "2027-02-10 08:00")
        self.release(lock_b, "2027-02-10 10:00", MONA)
        self.lock("LO-C3847", "1", "ValveC3847", MONA, "2027-02-10 11:00")
        lock_d = self.lock("LO-D3847", "1", "PumpD3847", "Omar3847", "2027-02-10 09:00")
        self.release(lock_d, "2027-02-10 11:30", "Omar3847")
        lock_e = self.lock("LO-E3847", "1", "PumpE3847", "Omar3847", "2027-02-08 09:00")
        self.release(lock_e, "2027-02-09 09:00", "Omar3847")
        self.lock("LO-F3847", "1", "PumpF3847", "Sara3847", "2027-02-11 09:00")
        gone = self.lock("LO-G3847", "1", "PumpG3847", "Gone3847", "2027-02-09 10:00")
        self.post_ok(
            f"/loto/{gone}",
            {
                "form": "withdraw",
                "reason": "Wrong3847",
                "actor": "Lead3847",
                "event_date": "2027-02-09",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))

    def lock(
        self, lock_id: str, site_id: str, equipment: str, owner: str, applied: str
    ) -> int:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": site_id,
                "equipment": equipment,
                "energy_source": "electrical as entered3847",
                "isolation_point": f"Disconnect {lock_id}",
                "device_kind": "lock",
                "applied_by": owner,
                "applied_at": applied,
                "work_task": "Seal3847",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM loto_entries WHERE lock_id=?", (lock_id,)
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row, lock_id)
        return int(row[0])

    def release(self, pk: int, released_at: str, released_by: str) -> None:
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": released_at,
                "released_by": released_by,
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.get_ok("/lock-owner-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "Lock owner board",
            "owners: 4",
            "live: 5",
            "still locked: 2",
            "released: 3",
            "released share: 60.00%",
            "withdrawn: 1",
            "after the moment: 1",
            "3 live · 2 still locked · 1 released · 3 equipment · 2 sites",
            "2 live · 0 still locked · 2 released · 2 equipment · 1 sites",
            "Sara3847",
            "Gone3847",
            "undefined",
            "LO-A3847",
            "PumpA3847",
            "1620 minutes",
            "&lt;b&gt;lead&lt;/b&gt;",
            "/lock-owner-board.csv?as_of=2027-02-10%2012%3A00",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>lead</b>", body)

        csv_body = self.get_ok("/lock-owner-board.csv?as_of=2027-02-10%2012%3A00")
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == AS_OF for r in rows[1:]))
        by_owner = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Mona3847 <b>lead</b>", by_owner)
        self.assertEqual(
            by_owner["'=Mona3847 <b>lead</b>"][2:6],
            ["3", "2", "1", "33.33%"],
        )
        self.assertEqual(by_owner["Omar3847"][2:6], ["2", "0", "2", "100.00%"])
        self.assertEqual(by_owner["Sara3847"][5], "undefined")

        # Releasing the oldest still-locked lock moves the board.
        self.release(self.lock_a, "2027-02-10 11:30", MONA)
        body = self.get_ok("/lock-owner-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "still locked: 1",
            "released: 4",
            "released share: 80.00%",
            "3 live · 1 still locked · 2 released · 3 equipment · 2 sites",
            "66.67%",
            "LO-C3847",
            "60 minutes",
        ):
            self.assertIn(needle, body)

    def test_no_as_of_and_bad_moment(self) -> None:
        body = self.get_ok("/lock-owner-board")
        self.assertIn("Lock owner board", body)
        self.assertIn("released share: undefined", body)
        body = self.get_ok("/lock-owner-board.csv")
        self.assertIn("as_of is empty", body)
        body = self.get_ok("/lock-owner-board?as_of=not-a-moment")
        self.assertIn("not-a-moment", body)
        self.assertNotIn("owners: 4", body)


if __name__ == "__main__":
    unittest.main()
