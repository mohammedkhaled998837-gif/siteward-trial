"""Scenario board counts a respelled scenario once.

Hand calculation first, as of 2027-02-10: "Fire 157000"
site A DR-A157000 2027-01-20 kind fire, conductor
"Mona 157000", expected 10 accounted 10; the same scenario
respelled "fire  157000" site B DR-B157000 2027-02-01 kind
FIRE, conductor "mona  157000", expected 10 accounted 8;
Smoke157000 site A DR-C157000 2027-02-08 expected 5
accounted 5. Expected: scenarios 2 not 3, live 3, fully
accounted 2, with missing 1, expected 25, accounted 23,
share 92.00%; Fire row live 2, fully 1, missing 1,
expected 20, accounted 18, share 90.00%, sites 2, kinds 1,
conductors 1, latest DR-B157000 9 days before. CSV header
+ 2 rows, live sum 3, "Fire 157000" once. Recording
DR-D157000 scenario "FIRE 157000" on 2027-02-09 expected 5
accounted 5 from the drills screen moves the board:
scenarios 2, live 4, fully 3, with missing 1, expected 30,
accounted 28, share 93.33%.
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


class ScenarioBoardRespelledWd157000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A157000", "Site B157000"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        drills = [
            (
                "DR-A157000",
                1,
                "2027-01-20",
                "fire",
                "Mona 157000",
                "Fire 157000",
                10,
                10,
            ),
            (
                "DR-B157000",
                2,
                "2027-02-01",
                "FIRE",
                "mona  157000",
                "fire  157000",
                10,
                8,
            ),
            (
                "DR-C157000",
                1,
                "2027-02-08",
                "smoke",
                "Omar157000",
                "Smoke157000",
                5,
                5,
            ),
        ]
        for drill_id, site, when, kind, by, scenario, exp, acc in drills:
            conn.execute(
                "INSERT INTO emergency_drills(drill_id, site_id,"
                " drill_date, kind, conducted_by, scenario,"
                " assembly_point, evacuation_seconds,"
                " expected_headcount, accounted_headcount,"
                " cadence_days, withdrawn)"
                " VALUES(?,?,?,?,?,?,?,?,?,?,?,0)",
                (drill_id, site, when, kind, by, scenario, "Gate A", 120, exp, acc, 90),
            )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/scenario-board{QUERY}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return body

    def test_respelled_scenario_counted_once(self) -> None:
        body = self.board()
        for text in (
            "scenarios: 2",
            "live drills: 3",
            "fully accounted: 2",
            "with missing: 1",
            "expected: 25",
            "accounted: 23",
            "accounted share: 92.00%",
            "Fire 157000",
            "90.00%",
            "2 sites · 1 kinds · 1 conductors",
            "DR-B157000",
            "9 days before",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Fire 157000"), 1)
        status, _h, body = self.c.request("GET", f"/scenario-board.csv{QUERY}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 3)
        self.assertEqual(body.count("Fire 157000"), 1)
        status, _h, body = self.c.post(
            "/drills",
            {
                "drill_id": "DR-D157000",
                "site_id": "1",
                "drill_date": "2027-02-09",
                "kind": "fire",
                "conducted_by": "Mona 157000",
                "scenario": "FIRE 157000",
                "assembly_point": "Gate A",
                "evacuation_seconds": "100",
                "expected_headcount": "5",
                "accounted_headcount": "5",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        moved = self.board()
        for text in (
            "scenarios: 2",
            "live drills: 4",
            "fully accounted: 3",
            "with missing: 1",
            "expected: 30",
            "accounted: 28",
            "accounted share: 93.33%",
        ):
            self.assertIn(text, moved)


if __name__ == "__main__":
    unittest.main()
