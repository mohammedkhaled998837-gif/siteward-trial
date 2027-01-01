"""Lockout/tagout board: per site at an entered moment.

Hand calculation first (29 CFR 1926.417 tags deenergized equipment
at all points where it can be energized; neither it nor 1910.147
sets a lock duration, so the board is read at a moment the manager
enters and invents none), as of 2027-02-10 12:00:
- Site A3453: LO-A1 applied 2027-02-09 12:00, unreleased, age
  1440 minutes; LO-A2 applied 08:00 released 10:00; LO-A3 applied
  2027-02-11 (after the moment, apart). Still 1, released 1,
  withdrawn 0, after 1, released share 1/2 = 50.00%, oldest LO-A1.
- Site B3453: LO-B1 applied 06:00 unreleased, age 360; LO-B2
  applied 2027-02-08 released 2027-02-09; LO-B3 withdrawn.
  Still 1, released 1, withdrawn 1, share 50.00%, oldest LO-B1.
- Site C3453: nothing recorded. Still 0, share undefined.
- Site =D3453: one withdrawn entry only. Still 0, released 0,
  withdrawn 1, share undefined.
Totals: sites 4, with still locked 2, nothing still locked 2,
still locked 2, released 2, withdrawn 2, after the moment 1.
CSV: header + 4 rows, the moment in every row, formula site
escaped. Releasing LO-B1 at 11:00 on the register screen moves
the board: still locked 1, released 3, B share 100.00%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
AS_OF = "2027-02-10 12:00"


class LotoBoard3453Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Today is the latest applied day; the board is still read
        # as of 2027-02-10 12:00, and a lock applied after today
        # is refused, so LO-A3-3453 cannot be entered earlier.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 11)))
        for name in ("Site A3453", "Site B3453", "Site C3453", "=D3453"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.lock("LO-A1-3453", "1", "PumpA3453", "2027-02-09 12:00")
        self.lock("LO-A2-3453", "1", "ValveA3453", "2027-02-10 08:00")
        self.release("LO-A2-3453", "2027-02-10 10:00")
        self.lock("LO-A3-3453", "1", "FanA3453", "2027-02-11 09:00")
        self.lock("LO-B1-3453", "2", "MixerB3453", "2027-02-10 06:00")
        self.lock("LO-B2-3453", "2", "PressB3453", "2027-02-08 09:00")
        self.release("LO-B2-3453", "2027-02-09 09:00")
        self.lock("LO-B3-3453", "2", "SawB3453", "2027-02-09 09:00")
        self.withdraw("LO-B3-3453")
        self.lock("LO-D1-3453", "4", "DrillD3453", "2027-02-09 09:00")
        self.withdraw("LO-D1-3453")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))

    def lock(self, lock_id: str, site: str, equipment: str, applied: str) -> None:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": site,
                "equipment": equipment,
                "energy_source": "electrical3453",
                "isolation_point": f"Disconnect {equipment}",
                "device_kind": "lock",
                "applied_by": "W3453",
                "applied_at": applied,
                "work_task": "Service3453",
                "notes": "",
            },
        )

    def pk(self, lock_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM loto_entries WHERE lock_id=?", (lock_id,)
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row, lock_id)
        return int(row[0])

    def release(self, lock_id: str, at: str) -> None:
        self.post_ok(
            f"/loto/{self.pk(lock_id)}",
            {"form": "release", "released_at": at, "released_by": "W3453"},
        )

    def withdraw(self, lock_id: str) -> None:
        self.post_ok(
            f"/loto/{self.pk(lock_id)}",
            {
                "form": "withdraw",
                "reason": "Wrong entry3453",
                "actor": "Dina3453",
                "event_date": "2027-02-09",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/loto-board?as_of={quote(AS_OF)}")
        self.assertIn("Lockout/tagout board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("with still locked: 2", body)
        self.assertIn("nothing still locked: 2", body)
        self.assertIn("still locked: 2", body)
        self.assertIn("released: 2", body)
        self.assertIn("withdrawn: 2", body)
        self.assertIn("after the moment: 1", body)
        self.assertIn("LO-A1-3453", body)
        self.assertIn("1440 minutes", body)
        self.assertIn("LO-B1-3453", body)
        self.assertIn("360 minutes", body)
        self.assertIn("50.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3453", body)
        self.assertNotIn("LO-A3-3453", body)

        rows = list(
            csv.reader(
                io.StringIO(self.get_ok(f"/loto-board.csv?as_of={quote(AS_OF)}"))
            )
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == AS_OF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3453", flat)
        self.assertIn("50.00%", flat)
        self.assertIn("1440", flat)

        self.release("LO-B1-3453", "2027-02-10 11:00")
        body = self.get_ok(f"/loto-board?as_of={quote(AS_OF)}")
        self.assertIn("still locked: 1", body)
        self.assertIn("released: 3", body)
        self.assertIn("100.00%", body)

    def test_no_moment_no_counts_and_bad_moment_named(self) -> None:
        body = self.get_ok("/loto-board")
        self.assertIn("Lockout/tagout board", body)
        self.assertIn("Enter the as-of moment", body)
        self.assertNotIn("still locked: 2", body)
        _status, _h, body = self.c.request("GET", "/loto-board.csv")
        self.assertIn("as_of is empty", str(body))
        body = self.get_ok("/loto-board?as_of=not-a-moment")
        self.assertIn("not-a-moment", body)
        self.assertNotIn("still locked: 2", body)
