"""Lock owner board: a respelled owner is one owner.

Hand calculation first, as of 2027-02-10 12:00, today 2027-02-10:
- "Mona 142000": LO-A142000 Pump142000 site 1 applied
  2027-02-01 09:00, released 2027-02-01 15:00.
- "mona  142000" (the same owner respelled): LO-B142000
  "PUMP142000" (the same equipment respelled) site 2 applied
  2027-02-03 09:00, still locked; age 7 days 3 hours = 10260
  minutes.
- Omar142000: LO-C142000 Mixer142000 site 2 applied
  2027-02-08 09:00, released 2027-02-08 10:00.
Expected: owners 2 not 3, live 3, still locked 1, released 2,
released share 66.67%. Mona's one row: 2 live, 1 still locked,
1 released, 50.00%, 1 equipment, 2 sites, oldest still locked
LO-B142000 at 10260 minutes. CSV is header + 2 rows, "Mona
142000" once under her first recorded spelling, live summing
to 3. The no-as-of recorded list also says owners 2 with Mona
at 2 entries recorded. Releasing LO-B142000 from its screen
by "MONA 142000" at 2027-02-10 11:00 moves the board: still
locked 0, released 3, share 100.00%, owners still 2, Mona
2 released at 100.00%.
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


class LockOwnerBoardRespelledWd142000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A142000", "Site B142000"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.lock(
            "LO-A142000", "1", "Pump142000", "Mona 142000", "2027-02-01 09:00"
        )
        self.release(a, "2027-02-01 15:00", "Mona 142000")
        self.lock_b = self.lock(
            "LO-B142000", "2", "PUMP142000", "mona  142000", "2027-02-03 09:00"
        )
        c = self.lock(
            "LO-C142000", "2", "Mixer142000", "Omar142000", "2027-02-08 09:00"
        )
        self.release(c, "2027-02-08 10:00", "Omar142000")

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
                "energy_source": "electrical as entered142000",
                "isolation_point": f"Disconnect {lock_id}",
                "device_kind": "lock",
                "applied_by": owner,
                "applied_at": applied,
                "work_task": "Seal142000",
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

    def test_respelled_owner_counts_once(self) -> None:
        body = self.get_ok("/lock-owner-board")
        for needle in ("owners: 2", "2 entries recorded"):
            self.assertIn(needle, body)
        body = self.get_ok("/lock-owner-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "owners: 2",
            "live: 3",
            "still locked: 1",
            "released: 2",
            "released share: 66.67%",
            "Mona 142000",
            "2 live · 1 still locked · 1 released · 1 equipment · 2 sites",
            "LO-B142000",
            "10260 minutes",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 142000"), 1)
        text = self.get_ok("/lock-owner-board.csv?as_of=2027-02-10%2012%3A00")
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(int(r["live"]) for r in rows), 3)
        mona = [r for r in rows if r["lock_owner"] == "Mona 142000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0]["live"], "2")
        self.assertEqual(mona[0]["released_share"], "50.00%")
        self.assertEqual(mona[0]["equipment"], "1")
        self.assertEqual(mona[0]["oldest_lock_id"], "LO-B142000")
        self.assertEqual(mona[0]["oldest_age_minutes"], "10260")
        self.release(self.lock_b, "2027-02-10 11:00", "MONA 142000")
        body = self.get_ok("/lock-owner-board?as_of=2027-02-10%2012%3A00")
        for needle in (
            "owners: 2",
            "still locked: 0",
            "released: 3",
            "released share: 100.00%",
            "2 live · 0 still locked · 2 released",
        ):
            self.assertIn(needle, body)
