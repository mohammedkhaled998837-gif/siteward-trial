"""Muster point board: named muster per muster point at a date.

Hand calculation first (README, Emergency drills: 29 CFR
1926.35(b)(3) requires accounting for all employees after
evacuation but names no muster point, so the point is read as
recorded and none is assumed), as of 2027-02-10:
- =Gate3807 <b>North</b>: DR1-3807 site A 2027-01-20 Ana
  accounted, Ben missing; DR2-3807 site B 2027-02-01 Cid and
  Dee accounted, Eve accounted then withdrawn (apart);
  DR3-3807 2027-02-15 Fay missing, after the date (apart).
  Named 4, accounted 3, missing 1, share 75.00%, drills 2,
  sites 2, latest DR2-3807 on 2027-02-01, 9 days before.
- Yard3807: DR1-3807 Gil accounted, Hal missing. Named 2,
  accounted 1, missing 1, share 50.00%, drills 1, sites 1,
  latest DR1-3807, 21 days before.
- Shed3807: Ida accounted only on withdrawn DR4-3807
  2027-02-05 (apart). Named 0, share undefined, no live named
  entry by then.
Totals: points 3, named 6, accounted 4, missing 2, accounted
share 66.67%, withdrawn entries 1, on withdrawn drills 1,
after as-of 1. CSV header + 3 rows, asof in every row, formula
point escaped. Adding Ivy accounted at Yard3807 on the drill
screen moves the board: named 7, accounted 5, share 71.43%.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
GATE = "=Gate3807 <b>North</b>"


class MusterPointBoard3807Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3807", "Site B3807"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.dr1 = self.drill("DR1-3807", "1", "2027-01-20")
        self.muster(self.dr1, "Ana3807", GATE, "accounted")
        self.muster(self.dr1, "Ben3807", GATE, "missing")
        self.muster(self.dr1, "Gil3807", "Yard3807", "accounted")
        self.muster(self.dr1, "Hal3807", "Yard3807", "missing")
        dr2 = self.drill("DR2-3807", "2", "2027-02-01")
        self.muster(dr2, "Cid3807", GATE, "accounted")
        self.muster(dr2, "Dee3807", GATE, "accounted")
        self.muster(dr2, "Eve3807", GATE, "accounted")
        self.post_ok(
            f"/drills/{dr2}",
            {
                "form": "muster_withdraw",
                "entry_id": str(self.entry_pk("Eve3807")),
                "reason": "counted twice3807",
                "actor": "Dina3807",
                "event_date": "2027-02-01",
            },
        )
        dr3 = self.drill("DR3-3807", "1", "2027-02-15")
        self.muster(dr3, "Fay3807", GATE, "missing")
        dr4 = self.drill("DR4-3807", "1", "2027-02-05")
        self.muster(dr4, "Ida3807", "Shed3807", "accounted")
        self.post_ok(
            f"/drills/{dr4}",
            {
                "form": "withdraw",
                "reason": "wrong site3807",
                "actor": "Dina3807",
                "event_date": "2027-02-05",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def entry_pk(self, name: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM drill_muster WHERE person_name=?", (name,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def drill(self, drill_id: str, site: str, day: str) -> int:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site,
                "drill_date": day,
                "kind": "fire",
                "conducted_by": "Dina3807",
                "scenario": "Board drill3807",
                "assembly_point": "Gate3807",
                "evacuation_seconds": "95",
                "expected_headcount": "4",
                "accounted_headcount": "3",
                "cadence_days": "30",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def muster(self, drill_pk: int, name: str, point: str, status: str) -> None:
        self.post_ok(
            f"/drills/{drill_pk}",
            {
                "form": "muster",
                "person_name": name,
                "muster_point": point,
                "status": status,
                "counted_by": "Dina3807",
                "counted_at": "09:42",
            },
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/muster-point-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Muster point board",
            "points: 3",
            "named: 6",
            "accounted: 4",
            "missing: 2",
            "withdrawn entries: 1",
            "on withdrawn drills: 1",
            "after as-of: 1",
            "accounted share: 66.67%",
            "75.00%",
            "50.00%",
            "undefined",
            "&lt;b&gt;North&lt;/b&gt;",
            "DR2-3807",
            "9 days before",
            "21 days before",
            "no live named entry by then",
            "/muster-point-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/muster-point-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Gate3807", text)
        self.muster(self.dr1, "Ivy3807", "Yard3807", "accounted")
        moved = self.board()
        self.assertIn("named: 7", moved)
        self.assertIn("accounted: 5", moved)
        self.assertIn("accounted share: 71.43%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("accounted share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("named:", bad)
        _status, _h, text = self.c.request("GET", "/muster-point-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
