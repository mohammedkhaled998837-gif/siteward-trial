"""Scenario board: emergency drills per scenario as recorded.

Hand calculation first, as of 2027-02-10. Source README
Emergency drills: 1926.35(b)(3) accounting for all employees
and 1926.35(e); no drill frequency, evacuation-time target,
scenario quota, or accounted-share target is assumed.
- =Fire4060: DR-A1-4060 site 1 2027-01-05 fire expected 10
  accounted 10; DR-A2-4060 site 2 2027-01-20 fire expected 8
  accounted 6; DR-A3-4060 site 1 2027-02-01 emergency
  expected 5 accounted 5. Live 3, fully accounted 2, with
  missing 1, expected 23, accounted 21, share 21/23 =
  91.30%, sites 2, kinds 2, conductors 2, latest DR-A3-4060
  9 days before.
- Smoke4060: DR-B1-4060 2027-01-10 expected 4 accounted 4;
  DR-B2-4060 withdrawn; DR-B3-4060 dated 2027-03-01, after
  as-of. Live 1, fully 1, share 100.00%, withdrawn 1,
  after 1.
- Flood4060: one withdrawn drill only. Live 0, share
  undefined, withdrawn 1.
Totals: scenarios 3, live drills 4, fully accounted 3, with
missing 1, expected 27, accounted 25, accounted share
25/27 = 92.59%, withdrawn 2, after as-of 1.
CSV: header + 3 rows, asof in every row, formula-leading
scenario escaped. Recording DR-B4-4060 on the drills screen
(Smoke4060, expected 2, accounted 1) moves the board: live
5, fully 3, with missing 2, expected 29, accounted 26,
share 26/29 = 89.66%.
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
QUERY = f"?asof={ASOF}"


class ScenarioBoard4060Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A4060", "Site B4060"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        # id, site, date, kind, conductor, scenario, expected,
        # accounted, withdrawn
        drills = [
            ("DR-A1-4060", 1, "2027-01-05", "fire", "Mona4060", "=Fire4060", 10, 10, 0),
            ("DR-A2-4060", 2, "2027-01-20", "fire", "Karim4060", "=Fire4060", 8, 6, 0),
            (
                "DR-A3-4060",
                1,
                "2027-02-01",
                "emergency",
                "Mona4060",
                "=Fire4060",
                5,
                5,
                0,
            ),
            ("DR-B1-4060", 1, "2027-01-10", "fire", "Mona4060", "Smoke4060", 4, 4, 0),
            ("DR-B2-4060", 1, "2027-01-12", "fire", "Mona4060", "Smoke4060", 4, 4, 1),
            ("DR-B3-4060", 1, "2027-03-01", "fire", "Mona4060", "Smoke4060", 4, 4, 0),
            (
                "DR-C1-4060",
                2,
                "2027-01-15",
                "emergency",
                "Sara4060",
                "Flood4060",
                3,
                3,
                1,
            ),
        ]
        for drill_id, site, when, kind, by, scenario, exp, acc, wd in drills:
            conn.execute(
                "INSERT INTO emergency_drills(drill_id, site_id,"
                " drill_date, kind, conducted_by, scenario,"
                " assembly_point, evacuation_seconds,"
                " expected_headcount, accounted_headcount,"
                " cadence_days, withdrawn)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    drill_id,
                    site,
                    when,
                    kind,
                    by,
                    scenario,
                    "Gate A",
                    120,
                    exp,
                    acc,
                    90,
                    wd,
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self, query: str = QUERY) -> str:
        status, _h, body = self.c.request("GET", f"/scenario-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return body

    def test_board_matches_hand_calculation(self) -> None:
        body = self.board()
        for text in (
            "scenarios: 3",
            "live drills: 4",
            "fully accounted: 3",
            "with missing: 1",
            "expected: 27",
            "accounted: 25",
            "accounted share: 92.59%",
            "withdrawn: 2",
            "after as-of: 1",
            "=Fire4060",
            "91.30%",
            "Smoke4060",
            "100.00%",
            "Flood4060",
            "undefined",
            "DR-A3-4060",
            "9 days before",
        ):
            self.assertIn(text, body)

    def test_csv_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/scenario-board.csv{QUERY}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        self.assertIn("'=Fire4060", body)
        status, _h, body = self.c.post(
            "/drills",
            {
                "drill_id": "DR-B4-4060",
                "site_id": "1",
                "drill_date": "2027-02-09",
                "kind": "fire",
                "conducted_by": "Mona4060",
                "scenario": "Smoke4060",
                "assembly_point": "Gate A",
                "evacuation_seconds": "100",
                "expected_headcount": "2",
                "accounted_headcount": "1",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        moved = self.board()
        for text in (
            "live drills: 5",
            "fully accounted: 3",
            "with missing: 2",
            "expected: 29",
            "accounted: 26",
            "accounted share: 89.66%",
        ):
            self.assertIn(text, moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("accounted share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("asof", bad)
        self.assertNotIn("live drills: 4", bad)
        _status, _h, body = self.c.request("GET", "/scenario-board.csv")
        self.assertIn("asof", body)
        self.assertNotIn("Smoke4060", body)


if __name__ == "__main__":
    unittest.main()
