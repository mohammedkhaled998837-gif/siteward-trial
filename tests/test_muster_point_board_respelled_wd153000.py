"""Muster point board: a respelled muster point is one point.

Hand calculation first, as of 2027-02-10:
- "Gate 153000", site A, DR-A153000 on 2027-01-20: Ana
  accounted, Ben missing.
- The same point respelled "gate  153000", site B,
  DR-B153000 on 2027-02-01: Cid and Dee accounted.
- Yard153000, site A, DR-C153000 on 2027-02-08: Eli missing.
Expected: points 2 not 3, named 5, accounted 3, missing 2,
accounted share 60.00%. Gate row: named 4, accounted 3,
missing 1, share 75.00%, drills 2, sites 2, latest
DR-B153000, 9 days before. Yard row: named 1, accounted 0,
share 0.00%, drills 1, sites 1, latest DR-C153000, 2 days
before. CSV header + 2 rows, named sum 5, "Gate 153000"
once. Adding Fay accounted at "GATE 153000" on DR-C153000
from the drill screen moves the board: points still 2,
named 6, accounted 4, share 66.67%, Gate named 5,
accounted 4, share 80.00%.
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


class MusterPointBoardRespelledWd153000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A153000", "Site B153000"):
            self.post_ok("/sites", {"name": name, **SITE})
        dr_a = self.drill("DR-A153000", "1", "2027-01-20")
        self.muster(dr_a, "Ana153000", "Gate 153000", "accounted")
        self.muster(dr_a, "Ben153000", "Gate 153000", "missing")
        dr_b = self.drill("DR-B153000", "2", "2027-02-01")
        self.muster(dr_b, "Cid153000", "gate  153000", "accounted")
        self.muster(dr_b, "Dee153000", "gate  153000", "accounted")
        self.dr_c = self.drill("DR-C153000", "1", "2027-02-08")
        self.muster(self.dr_c, "Eli153000", "Yard153000", "missing")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def drill(self, drill_id: str, site: str, day: str) -> int:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site,
                "drill_date": day,
                "kind": "fire",
                "conducted_by": "Dina153000",
                "scenario": "Board drill153000",
                "assembly_point": "Gate153000",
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
                "counted_by": "Dina153000",
                "counted_at": "09:42",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/muster-point-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_point_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "points: 2",
            "named: 5",
            "accounted: 3",
            "missing: 2",
            "accounted share: 60.00%",
            "4 named · 3 accounted · 1 missing",
            "2 drills · 2 sites",
            "75.00%",
            "DR-B153000",
            "9 days before",
            "1 named · 0 accounted · 1 missing",
            "1 drills · 1 sites",
            "0.00%",
            "DR-C153000",
            "2 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Gate 153000"), 1)
        status, _h, text = self.c.request("GET", f"/muster-point-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 5)
        self.assertEqual(text.count("Gate 153000"), 1)
        gate = [r for r in rows[1:] if r[1] == "Gate 153000"]
        self.assertEqual(len(gate), 1)
        self.assertEqual(gate[0][2:6], ["4", "3", "1", "0"])
        self.assertEqual(
            gate[0][8:13], ["75.00%", "2", "2", "DR-B153000", "2027-02-01"]
        )
        self.muster(self.dr_c, "Fay153000", "GATE 153000", "accounted")
        moved = self.board()
        for needle in (
            "points: 2",
            "named: 6",
            "accounted: 4",
            "accounted share: 66.67%",
            "5 named · 4 accounted · 1 missing",
            "80.00%",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
