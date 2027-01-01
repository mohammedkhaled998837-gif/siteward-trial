"""Lock releaser board: releases per releaser at a moment.

Hand calculation first (README, Lockout/tagout: 29 CFR
1926.417 tags identify the equipment being worked on, 1910.147
defines the authorized employee; a release by someone other
than the applier is named on the record, and neither standard
sets a releaser quota, own-lock target or lock duration, so
none is assumed), as of 2027-02-10 12:00:
- "=Mona3960 <b>lead</b>": LO-A1-3960 own Pump3960 site 1
  released 2027-02-01 15:00; LO-B1-3960 Karim3960's Mixer3960
  site 2 released 2027-02-03 12:00; LO-A3-3960 withdrawn;
  LO-A4-3960 released 2027-02-15, after. Live 2, own 1,
  someone else's 1, own-lock share 50.00%, equipment 2,
  sites 2, lock owners 2, latest LO-B1-3960, 10080 minutes
  before.
- Omar3960: LO-A2-3960 Mona's Pump3960 site 1 released
  2027-02-09 12:00; LO-B2-3960 own Mixer3960 site 2 released
  2027-02-08 10:00. Live 2, own 1, someone else's 1, share
  50.00%, latest LO-A2-3960, 1440 minutes before.
- Sara3960: LO-B3-3960 released 2027-02-20 only, after.
  Live 0, share undefined, no live release by then.
Totals: releasers 3, live releases 4, own 2, someone else's 2,
own-lock share 50.00%, withdrawn 1, after the moment 2. CSV
header + 3 rows, as_of in every row, formula releaser escaped.
Releasing LO-C1-3960 (Karim3960's, still locked) from its
screen by Sara3960 at 2027-02-10 11:00 moves the board: live
5, own 2, someone else's 3, share 40.00%, Sara live 1,
someone else's 1, share 0.00%.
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
MONA = "=Mona3960 <b>lead</b>"


class LockReleaserBoard3960Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Today is the latest release day; the board is still read
        # as of 2027-02-10 12:00, and a lock applied or released
        # after today is refused, so the later releases cannot
        # be entered earlier.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A3960", "Site B3960"):
            self.post_ok("/sites", {"name": name, **SITE})
        a1 = self.lock("LO-A1-3960", "1", "Pump3960", MONA, "2027-02-01 09:00")
        self.release(a1, "2027-02-01 15:00", MONA)
        b1 = self.lock("LO-B1-3960", "2", "Mixer3960", "Karim3960", "2027-02-03 09:00")
        self.release(b1, "2027-02-03 12:00", MONA)
        a2 = self.lock("LO-A2-3960", "1", "Pump3960", MONA, "2027-02-05 09:00")
        self.release(a2, "2027-02-09 12:00", "Omar3960")
        b2 = self.lock("LO-B2-3960", "2", "Mixer3960", "Omar3960", "2027-02-08 09:00")
        self.release(b2, "2027-02-08 10:00", "Omar3960")
        a3 = self.lock("LO-A3-3960", "1", "Crane3960", MONA, "2027-02-06 09:00")
        self.release(a3, "2027-02-06 12:00", MONA)
        self.post_ok(
            f"/loto/{a3}",
            {
                "form": "withdraw",
                "reason": "Wrong3960",
                "actor": "Lead3960",
                "event_date": "2027-02-06",
            },
        )
        a4 = self.lock("LO-A4-3960", "1", "Crane3960", MONA, "2027-02-14 09:00")
        self.release(a4, "2027-02-15 09:00", MONA)
        b3 = self.lock("LO-B3-3960", "2", "Mixer3960", "Sara3960", "2027-02-19 09:00")
        self.release(b3, "2027-02-20 09:00", "Sara3960")
        self.lock_c1 = self.lock(
            "LO-C1-3960", "1", "Pump3960", "Karim3960", "2027-02-10 09:00"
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
                "energy_source": "electrical as entered3960",
                "isolation_point": f"Disconnect {lock_id}",
                "device_kind": "lock",
                "applied_by": owner,
                "applied_at": applied,
                "work_task": "Seal3960",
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
        body = self.get_ok("/lock-releaser-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "releasers: 3",
            "live releases: 4",
            "own lock: 2",
            "someone else's lock: 2",
            "own-lock share: 50.00%",
            "withdrawn: 1",
            "after the moment: 2",
            "=Mona3960 &lt;b&gt;lead&lt;/b&gt;",
            (
                "2 live · 1 own lock · 1 someone else's lock · 2 equipment"
                " · 2 sites · 2 lock owners"
            ),
            "LO-B1-3960",
            "10080 minutes",
            "Omar3960",
            "LO-A2-3960",
            "1440 minutes",
            "Sara3960",
            "no live release by then",
            "undefined",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>lead</b>", body)
        _status, _h, text = self.c.request(
            "GET", "/lock-releaser-board.csv?as_of=2027-02-10%2012%3A00"
        )
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == AS_OF for row in rows[1:]))
        self.assertIn("'=Mona3960", text)
        # Releasing Karim3960's still-locked LO-C1-3960 from its
        # screen by Sara3960 moves the board.
        self.release(self.lock_c1, "2027-02-10 11:00", "Sara3960")
        moved = self.get_ok("/lock-releaser-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "live releases: 5",
            "own lock: 2",
            "someone else's lock: 3",
            "own-lock share: 40.00%",
            "1 live · 0 own lock · 1 someone else's lock",
            "0.00%",
        ):
            self.assertIn(needle, moved)

    def test_no_as_of_and_bad_as_of(self) -> None:
        body = self.get_ok("/lock-releaser-board")
        self.assertIn("releasers: 3", body)
        self.assertIn("no moment is assumed", body)
        self.assertIn("own-lock share: undefined", body)
        bad = self.get_ok("/lock-releaser-board?as_of=2027-13-40%2012%3A00")
        self.assertIn("2027-13-40 12:00", bad)
        self.assertIn("No counts are shown", bad)
        _status, _h, text = self.c.request("GET", "/lock-releaser-board.csv")
        self.assertIn("as_of is empty", text)


if __name__ == "__main__":
    unittest.main()
