"""Assembly point board: emergency drills per assembly point.

Hand calculation first (README, Emergency drills: 1926.35(b)(3)
accounting procedures and 1926.35(e) plan review; that text
names no assembly point and sets no accounted share or
evacuation-time target, so none is assumed), as of 2027-02-10:
- =Gate4074 <b>north</b>: A 2027-01-20 fire Mona4074 Smoke4074
  expected 10 accounted 9 evac 120s; B 2027-02-01 evacuation
  Omar4074 Flood4074 expected 10 accounted 10 evac 90s;
  A 2027-02-05 withdrawn (apart); A 2027-02-15 after (apart).
  Live 2, fully accounted 1, with missing 1, expected 20,
  accounted 19, missing 1, share 95.00%, sites 2, kinds 2,
  conductors 2, scenarios 2, latest 2027-02-01 (9 days
  before), fastest live 90s.
- Yard4074: A 2027-02-08 fire Omar4074 expected 5 accounted 0.
  Live 1, share 0.00%, latest 2 days before.
- Depot4074: B 2027-02-20 only, after the date. Live 0,
  share undefined, no live drill by then.
Totals: points 3, live drills 3, withdrawn 1, after as-of 2,
fully accounted 1, with missing 2, expected 25, accounted 19,
missing 6, accounted share 76.00%. CSV header + 3 rows, asof
in every row, formula point escaped. Recording a Depot4074
drill at B 2027-02-10 expected 4 accounted 4 on the drills
screen moves the board: live 4, expected 29, accounted 23,
share 79.31%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
GATE = "=Gate4074 <b>north</b>"


class AssemblyPointBoard4074Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4074", "Site B4074"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.drill(
            "DR-A1-4074",
            1,
            "2027-01-20",
            "fire",
            "Mona4074",
            "Smoke4074",
            GATE,
            120,
            10,
            9,
        )
        self.drill(
            "DR-B1-4074",
            2,
            "2027-02-01",
            "emergency evacuation",
            "Omar4074",
            "Flood4074",
            GATE,
            90,
            10,
            10,
        )
        gone = self.drill(
            "DR-A2-4074",
            1,
            "2027-02-05",
            "fire",
            "Mona4074",
            "Smoke4074",
            GATE,
            100,
            8,
            8,
        )
        self.post_ok(
            f"/drills/{gone}",
            {
                "form": "withdraw",
                "reason": "wrong point4074",
                "actor": "Mona4074",
                "event_date": "2027-02-05",
            },
        )
        self.drill(
            "DR-A3-4074",
            1,
            "2027-02-15",
            "fire",
            "Mona4074",
            "Smoke4074",
            GATE,
            100,
            8,
            8,
        )
        self.drill(
            "DR-A4-4074",
            1,
            "2027-02-08",
            "fire",
            "Omar4074",
            "Smoke4074",
            "Yard4074",
            300,
            5,
            0,
        )
        self.drill(
            "DR-B2-4074",
            2,
            "2027-02-20",
            "fire",
            "Sara4074",
            "Smoke4074",
            "Depot4074",
            60,
            4,
            4,
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def drill(
        self,
        drill_id,
        site_id,
        when,
        kind,
        conductor,
        scenario,
        point,
        seconds,
        expected,
        accounted,
    ) -> int:
        headers = self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": str(site_id),
                "drill_date": when,
                "kind": kind,
                "conducted_by": conductor,
                "scenario": scenario,
                "assembly_point": point,
                "evacuation_seconds": str(seconds),
                "expected_headcount": str(expected),
                "accounted_headcount": str(accounted),
                "cadence_days": "90",
                "notes": "",
            },
        )
        location = dict(headers).get("Location", "")
        if location.rstrip("/").rsplit("/", 1)[-1].isdigit():
            return int(location.rstrip("/").rsplit("/", 1)[-1])
        import sqlite3

        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/assembly-point-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Assembly point board",
            "assembly points: 3",
            "live drills: 3",
            "withdrawn: 1",
            "after as-of: 2",
            "fully accounted: 1",
            "with missing: 2",
            "expected: 25",
            "accounted: 19",
            "missing: 6",
            "accounted share: 76.00%",
            "95.00%",
            "0.00%",
            "undefined",
            "&lt;b&gt;north&lt;/b&gt;",
            "2027-02-01",
            "9 days before",
            "2 days before",
            "fastest live 90s",
            "no live drill by then",
            "/assembly-point-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/assembly-point-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Gate4074", text)
        self.drill(
            "DR-B3-4074",
            2,
            "2027-02-10",
            "fire",
            "Sara4074",
            "Smoke4074",
            "Depot4074",
            60,
            4,
            4,
        )
        moved = self.board()
        self.assertIn("live drills: 4", moved)
        self.assertIn("expected: 29", moved)
        self.assertIn("accounted: 23", moved)
        self.assertIn("accounted share: 79.31%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("accounted share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live drills:", bad)
        _status, _h, text = self.c.request("GET", "/assembly-point-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
