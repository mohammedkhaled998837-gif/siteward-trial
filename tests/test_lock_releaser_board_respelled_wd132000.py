"""Lock releaser board: a respelled releaser is one releaser.

Hand calculation first, as of 2027-02-10 12:00, today 2027-02-10:
- "Mona 132000": LO-A132000 own Pump132000 site 1 released
  2027-02-01 15:00.
- "mona  132000" (the same releaser respelled): LO-B132000
  Karim132000's "PUMP132000" (the same equipment respelled)
  site 2 released 2027-02-03 12:00.
- Omar132000: LO-C132000 own Mixer132000 site 2 released
  2027-02-08 10:00.
Expected: releasers 2 not 3, live releases 3, own lock 2,
someone else's lock 1, own-lock share 66.67%. Mona's one row:
2 live, 1 own, 1 someone else's, 50.00%, 1 equipment, 2 sites,
2 lock owners, latest LO-B132000. CSV is header + 2 rows,
"Mona 132000" once under her first recorded spelling, live
summing to 3. Releasing LO-D132000 (Karim132000's, still
locked) from its screen by "MONA 132000" at 2027-02-10 11:00
moves the board: live 4, own 2, someone else's 2, share
50.00%, releasers still 2, Mona 3 live.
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


class LockReleaserBoardRespelledWd132000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A132000", "Site B132000"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.lock(
            "LO-A132000", "1", "Pump132000", "Mona 132000", "2027-02-01 09:00"
        )
        self.release(a, "2027-02-01 15:00", "Mona 132000")
        b = self.lock(
            "LO-B132000", "2", "PUMP132000", "Karim132000", "2027-02-03 09:00"
        )
        self.release(b, "2027-02-03 12:00", "mona  132000")
        c = self.lock(
            "LO-C132000", "2", "Mixer132000", "Omar132000", "2027-02-08 09:00"
        )
        self.release(c, "2027-02-08 10:00", "Omar132000")
        self.lock_d = self.lock(
            "LO-D132000", "1", "Pump132000", "Karim132000", "2027-02-10 09:00"
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def lock(
        self, lock_id: str, site_id: str, equipment: str, owner: str, applied: str
    ) -> int:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": site_id,
                "equipment": equipment,
                "energy_source": "electrical as entered132000",
                "isolation_point": f"Disconnect {lock_id}",
                "device_kind": "lock",
                "applied_by": owner,
                "applied_at": applied,
                "work_task": "Seal132000",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM loto_entries").fetchone()
        conn.close()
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

    def test_respelled_releaser_counts_once(self) -> None:
        body = self.get_ok("/lock-releaser-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "releasers: 2",
            "live releases: 3",
            "own lock: 2",
            "someone else's lock: 1",
            "own-lock share: 66.67%",
            "Mona 132000",
            (
                "2 live · 1 own lock · 1 someone else's lock · 1 equipment"
                " · 2 sites · 2 lock owners"
            ),
            "LO-B132000",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 132000"), 1)
        text = self.get_ok("/lock-releaser-board.csv?as_of=2027-02-10%2012%3A00")
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(int(r["live"]) for r in rows), 3)
        mona = [r for r in rows if r["releaser"] == "Mona 132000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0]["live"], "2")
        self.assertEqual(mona[0]["own_lock_share"], "50.00%")
        self.assertEqual(mona[0]["equipment"], "1")
        self.release(self.lock_d, "2027-02-10 11:00", "MONA 132000")
        body = self.get_ok("/lock-releaser-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "releasers: 2",
            "live releases: 4",
            "someone else's lock: 2",
            "own-lock share: 50.00%",
            "3 live · 1 own lock · 2 someone else's lock",
        ):
            self.assertIn(needle, body)
