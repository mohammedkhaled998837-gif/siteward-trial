"""Counter board: named muster per counter at a date.

Hand calculation first (README, Emergency drills: 29 CFR
1926.35(b)(3) procedures to account for all employees after
evacuation, 1926.35(e) training and review; that text names no
counter and sets no accounted share to reach, so no counting
quota or share target is assumed), as of 2027-02-10:
- "=Mona3905 <x>": DR-M1 (site A, 2027-01-20) P1 Gate A
  accounted, P2 Gate A missing, P3 Yard accounted; DR-M2
  (site B, 2027-02-01) P4 Gate B accounted. Live named 4,
  accounted 3, missing 1 (P2 named), share 3/4 = 75.00%,
  drills 2, sites 2, muster points 3, latest live drill DR-M2
  on 2027-02-01, 9 days before. Apart: P5 on DR-M1 withdrawn
  entry 1, P6 on withdrawn drill DR-W1 1, P7 on DR-F1 held
  2027-02-20 after the date 1.
- Omar3905: DR-M1 Q1 Gate A accounted, DR-M2 Q2 Gate B
  accounted. Named 2, accounted 2, missing 0, share 100.00%,
  drills 2, sites 2, points 2, latest DR-M2, 9 days before.
- Sara3905: R1 missing on withdrawn drill DR-W1 only. Named 0,
  share undefined, no live named entry, on withdrawn drills 1.
- Lina3905: S1 accounted on DR-F1 after the date only. Named 0,
  share undefined, after as-of 1.
Totals: counters 4, named 6, accounted 5, missing 1, accounted
share 5/6 = 83.33%, withdrawn entries 1, on withdrawn drills 2,
after as-of 2. CSV header + 4 rows, asof in every row, formula
counter escaped. Withdrawing Mona's missing entry P2 on the
drill screen moves the board: named 5, missing 0, accounted
share 5/5 = 100.00%. Without as-of the share is undefined and
the CSV is refused by name; a bad date is named with no counts.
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
MONA = "=Mona3905 <x>"


class CounterBoard3905Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3905", "Site B3905"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        drills = [
            # code, site, date, withdrawn
            ("DR-M1", 1, "2027-01-20", 0),
            ("DR-M2", 2, "2027-02-01", 0),
            ("DR-W1", 1, "2027-01-25", 1),
            ("DR-F1", 1, "2027-02-20", 0),
        ]
        drill_pk = {}
        for code, site, drill_date, withdrawn in drills:
            cur = conn.execute(
                "INSERT INTO emergency_drills(drill_id, site_id, drill_date, "
                "kind, conducted_by, scenario, assembly_point, "
                "evacuation_seconds, expected_headcount, "
                "accounted_headcount, cadence_days, withdrawn) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    code,
                    site,
                    drill_date,
                    "evacuation",
                    "Lead3905",
                    "Fire drill",
                    "Gate A",
                    180,
                    4,
                    3,
                    90,
                    withdrawn,
                ),
            )
            drill_pk[code] = cur.lastrowid
        entries = [
            # drill, person, point, status, counter, withdrawn
            ("DR-M1", "P1", "Gate A", "accounted", MONA, 0),
            ("DR-M1", "P2", "Gate A", "missing", MONA, 0),
            ("DR-M1", "P3", "Yard", "accounted", MONA, 0),
            ("DR-M2", "P4", "Gate B", "accounted", MONA, 0),
            ("DR-M1", "P5", "Gate A", "accounted", MONA, 1),
            ("DR-W1", "P6", "Gate A", "accounted", MONA, 0),
            ("DR-F1", "P7", "Gate A", "accounted", MONA, 0),
            ("DR-M1", "Q1", "Gate A", "accounted", "Omar3905", 0),
            ("DR-M2", "Q2", "Gate B", "accounted", "Omar3905", 0),
            ("DR-W1", "R1", "Gate A", "missing", "Sara3905", 0),
            ("DR-F1", "S1", "Gate A", "accounted", "Lina3905", 0),
        ]
        for drill, person, point, status, counter, withdrawn in entries:
            conn.execute(
                "INSERT INTO drill_muster(drill_id, person_name, "
                "muster_point, status, counted_by, counted_at, withdrawn) "
                "VALUES(?,?,?,?,?,?,?)",
                (
                    drill_pk[drill],
                    person,
                    point,
                    status,
                    counter,
                    "09:42",
                    withdrawn,
                ),
            )
        conn.commit()
        conn.close()
        self.drill_m1 = drill_pk["DR-M1"]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/counter-board{query}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_board_counts_match_hand_calc(self) -> None:
        body = self.board()
        for text in (
            "Counter board",
            "counters: 4",
            "named: 6",
            "accounted: 5",
            "missing: 1",
            "withdrawn entries: 1",
            "on withdrawn drills: 2",
            "after as-of: 2",
            "accounted share: 83.33%",
            "=Mona3905 &lt;x&gt;",
            "75.00%",
            "P2",
            "DR-M2",
            "2027-02-01",
            "9 days before",
            "Omar3905",
            "100.00%",
            "Sara3905",
            "Lina3905",
            "undefined",
            "no live named entry",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<x>", body.replace("&lt;x&gt;", ""))

    def test_csv_screen_move_and_refusals(self) -> None:
        status, _h, body = self.c.request("GET", f"/counter-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3905 <x>", body)
        mona = next(r for r in rows[1:] if "Mona3905" in r[1])
        self.assertEqual(mona[2:11], ["4", "3", "1", "1", "1", "1", "75.00%", "2", "2"])
        self.assertEqual(mona[11], "3")
        conn = sqlite3.connect(self.db)
        entry_pk = conn.execute(
            "SELECT id FROM drill_muster WHERE person_name='P2'"
        ).fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(
            f"/drills/{self.drill_m1}",
            {
                "form": "muster_withdraw",
                "entry_id": str(entry_pk),
                "reason": "counted at the wrong point3905",
                "actor": "Lead3905",
                "event_date": "2027-02-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        body = self.board()
        for text in (
            "named: 5",
            "missing: 0",
            "accounted share: 100.00%",
            "withdrawn entries: 2",
        ):
            self.assertIn(text, body)
        body = self.board("")
        self.assertIn("undefined", body)
        status, _h, body = self.c.request("GET", "/counter-board.csv")
        self.assertIn("asof is empty", body)
        body = self.board("?asof=2027-13-40")
        self.assertIn("not a valid", body)
        self.assertNotIn("counters: 4", body)


if __name__ == "__main__":
    unittest.main()
