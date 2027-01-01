"""Assembly point board counts a respelled point once.

Hand calculation first, as of 2027-02-10:
- "Gate A146000" site A 2027-01-20 fire Mona 146000
  Smoke 146000 expected 10 accounted 9, 120s.
- "gate  a146000" site B 2027-02-01 evacuation
  "mona  146000" "smoke  146000" expected 10 accounted 10,
  90s. Same point, conductor and scenario respelled.
- Yard146000 site A 2027-02-08 fire Omar 146000 expected 5
  accounted 0.
Expected: points 2, live 3, fully 1, with missing 2,
expected 25, accounted 19, missing 6, share 76.00%.
Gate row: live 2, fully 1, with missing 1, expected 20,
accounted 19, missing 1, share 95.00%, sites 2, kinds 2,
conductors 1, scenarios 1, latest DR-B146000 9 days before,
fastest 90s. CSV header + 2 rows, live sum 3, Gate once.
Recording "GATE A146000" 2027-02-09 expected 5 accounted 5
moves board: points 2, live 4, expected 30, accounted 24,
share 80.00%.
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


class AssemblyPointRespelledWd146000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A146000", "Site B146000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.drill(
            "DR-A146000",
            1,
            "2027-01-20",
            "fire",
            "Mona 146000",
            "Smoke 146000",
            "Gate A146000",
            120,
            10,
            9,
        )
        self.drill(
            "DR-B146000",
            2,
            "2027-02-01",
            "emergency evacuation",
            "mona  146000",
            "smoke  146000",
            "gate  a146000",
            90,
            10,
            10,
        )
        self.drill(
            "DR-C146000",
            1,
            "2027-02-08",
            "fire",
            "Omar 146000",
            "Smoke 146000",
            "Yard146000",
            300,
            5,
            0,
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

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
    ) -> None:
        self.post_ok(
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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/assembly-point-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_point_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "assembly points: 2",
            "live drills: 3",
            "fully accounted: 1",
            "with missing: 2",
            "expected: 25",
            "accounted: 19",
            "missing: 6",
            "accounted share: 76.00%",
            "95.00%",
            "2 live",
            "20 expected",
            "19 accounted",
            "1 missing",
            "2 sites",
            "2 kinds",
            "1 conductors",
            "1 scenarios",
            "DR-B146000",
            "9 days before",
            "fastest live 90s",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Gate A146000"), 1, body)
        status, _h, text = self.c.request(
            "GET", f"/assembly-point-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3, rows)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3, rows)
        gate = [r for r in rows[1:] if r[1] == "Gate A146000"]
        self.assertEqual(len(gate), 1, rows)
        # live, fully, with_missing, expected, accounted, missing,
        # share, sites, kinds, conductors, scenarios
        self.assertEqual(
            gate[0][2:15],
            ["2", "0", "0", "1", "1", "20", "19", "1", "95.00%", "2", "2", "1", "1"],
            gate,
        )
        self.drill(
            "DR-D146000",
            1,
            "2027-02-09",
            "fire",
            "MONA 146000",
            "Smoke 146000",
            "GATE A146000",
            80,
            5,
            5,
        )
        moved = self.board()
        for needle in (
            "assembly points: 2",
            "live drills: 4",
            "expected: 30",
            "accounted: 24",
            "accounted share: 80.00%",
        ):
            self.assertIn(needle, moved)


if __name__ == "__main__":
    unittest.main()
