"""Counter board counts a respelled counter once.

Hand calculation first, as of 2027-02-10:
- "Mona 142000" on DR-A142000 (Alpha142000, 2027-01-20):
  P1 Gate A accounted, P2 Gate A missing.
- "mona  142000" (double space) on DR-B142000 (Beta142000,
  2027-02-01): P3 "gate  a" accounted, P4 Yard accounted.
- Omar142000 on DR-A142000: Q1 Gate A accounted.
One counter however spelled: counters 2, named 5, accounted 4,
missing 1, accounted share 4/5 = 80.00%. Mona's row: named 4,
accounted 3, missing 1 with P2 named, share 75.00%, drills 2,
sites 2, muster points 2 (Gate A counted once), latest live
drill DR-B142000 on 2027-02-01, 9 days before. CSV is a header
plus 2 rows and its named column sums to 5. Withdrawing P2 on
the drills screen moves the board: named 4, accounted 4,
missing 0, share 100.00%, counters still 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_gfci_board3529 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class CounterBoardRespelledWd142000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Alpha142000", "Beta142000"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        drill_pk = {}
        for code, site, drill_date in (
            ("DR-A142000", 1, "2027-01-20"),
            ("DR-B142000", 2, "2027-02-01"),
        ):
            cur = conn.execute(
                "INSERT INTO emergency_drills(drill_id, site_id, drill_date, "
                "kind, conducted_by, scenario, assembly_point, "
                "evacuation_seconds, expected_headcount, "
                "accounted_headcount, cadence_days, withdrawn) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,0)",
                (
                    code,
                    site,
                    drill_date,
                    "evacuation",
                    "Lead142000",
                    "Fire drill",
                    "Gate A",
                    180,
                    4,
                    3,
                    90,
                ),
            )
            drill_pk[code] = cur.lastrowid
        entries = [
            ("DR-A142000", "P1", "Gate A", "accounted", "Mona 142000"),
            ("DR-A142000", "P2", "Gate A", "missing", "Mona 142000"),
            ("DR-B142000", "P3", "gate  a", "accounted", "mona  142000"),
            ("DR-B142000", "P4", "Yard", "accounted", "mona  142000"),
            ("DR-A142000", "Q1", "Gate A", "accounted", "Omar142000"),
        ]
        for drill, person, point, status, counter in entries:
            conn.execute(
                "INSERT INTO drill_muster(drill_id, person_name, "
                "muster_point, status, counted_by, counted_at, withdrawn) "
                "VALUES(?,?,?,?,?,?,0)",
                (drill_pk[drill], person, point, status, counter, "09:42"),
            )
        conn.commit()
        conn.close()
        self.drill_a = drill_pk["DR-A142000"]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/counter-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_respelled_counter_counted_once(self) -> None:
        body = self.board()
        for text in (
            "counters: 2",
            "named: 5",
            "accounted: 4",
            "missing: 1",
            "accounted share: 80.00%",
            "Mona 142000",
            "4 named · 3 accounted · 1 missing",
            "75.00%",
            "2 drills · 2 sites · 2 muster points",
            "missing named: P2",
            "DR-B142000 on 2027-02-01, 9 days before",
            "Omar142000",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Mona 142000"), 1)
        status, _h, body = self.c.request("GET", f"/counter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 5)
        mona = next(r for r in rows[1:] if "142000" in r[1] and "Omar" not in r[1])
        self.assertEqual(mona[1], "Mona 142000")
        self.assertEqual(
            mona[2:12], ["4", "3", "1", "0", "0", "0", "75.00%", "2", "2", "2"]
        )
        conn = sqlite3.connect(self.db)
        entry_pk = conn.execute(
            "SELECT id FROM drill_muster WHERE person_name='P2'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/drills/{self.drill_a}",
            {
                "form": "muster_withdraw",
                "entry_id": str(entry_pk),
                "reason": "counted at the wrong point142000",
                "actor": "Lead142000",
                "event_date": "2027-02-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.board()
        for text in (
            "counters: 2",
            "named: 4",
            "accounted: 4",
            "missing: 0",
            "accounted share: 100.00%",
        ):
            self.assertIn(text, body)


if __name__ == "__main__":
    unittest.main()
