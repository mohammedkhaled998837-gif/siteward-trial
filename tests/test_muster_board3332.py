"""Muster roll board: latest drill headcount per site, by name.

Hand calculation first (asof 2027-03-10):
- North3332 old drill 2027-01-10 expected 10 accounted 10;
  latest 2027-03-01 expected 12 accounted 9 cadence 30:
  missing 3, share 75.00%, next due 2027-03-31, 9 days since.
  Named standing: accounted 8, missing 2 (=Mia3332, Noah3332),
  one withdrawn accounted entry excluded: named 10, gap 2.
- South3332 latest standing 2027-02-01 expected 5 accounted 5
  cadence 30: due 2027-03-03, overdue 7 days, share 100.00%,
  named accounted 5, gap 0. Withdrawn drill 2027-03-05
  expected 50 and future drill 2027-03-20 expected 99 ignored.
- East3332 no drill: named apart, share undefined.
Totals: sites 3, with drill 2, without drill 1, overdue 1,
expected 17, accounted 14, missing 3, share 82.35%,
named accounted 13, named missing 2, unnamed gap 2.
Correcting Noah3332 to accounted on the drill screen moves the
board: named accounted 14, named missing 1. Before any drill
the share is undefined, never 0; a bad asof is refused by name
with no counts.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_gate_board3293 import SITE
from tests.test_import_form_bugs import Client


class MusterBoard3332Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Today is the latest drill day; the board is still read
        # as of 2027-03-10, and a drill dated after today is
        # refused, so DR-S3-3332 cannot be entered earlier.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 20)))
        for name in ("North3332", "South3332", "East3332"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.drill("DR-N0-3332", "1", "2027-01-10", 10, 10, 30)
        north = self.drill("DR-N1-3332", "1", "2027-03-01", 12, 9, 30)
        for i in range(8):
            self.muster(north, f"Acc{i}3332", "Gate A3332", "accounted")
        self.muster(north, "=Mia3332", "Gate A3332", "missing")
        self.muster(north, "Noah3332", "Gate B3332", "missing")
        self.muster(north, "Gone3332", "Gate A3332", "accounted")
        self.post_ok(
            f"/drills/{north}",
            {
                "form": "muster_withdraw",
                "entry_id": str(self.entry_pk("Gone3332")),
                "reason": "counted twice3332",
                "actor": "Dina3332",
                "event_date": "2027-03-01",
            },
        )
        south = self.drill("DR-S1-3332", "2", "2027-02-01", 5, 5, 30)
        for i in range(5):
            self.muster(south, f"South{i}3332", "Yard3332", "accounted")
        withdrawn = self.drill("DR-S2-3332", "2", "2027-03-05", 50, 50, 30)
        self.post_ok(
            f"/drills/{withdrawn}",
            {
                "form": "withdraw",
                "reason": "wrong site3332",
                "actor": "Dina3332",
                "event_date": "2027-03-05",
            },
        )
        self.drill("DR-S3-3332", "2", "2027-03-20", 99, 99, 30)
        self.north = north

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry_pk(self, name: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM drill_muster WHERE person_name=?", (name,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def drill(
        self,
        drill_id: str,
        site: str,
        day: str,
        expected: int,
        accounted: int,
        cad: int,
    ) -> int:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site,
                "drill_date": day,
                "kind": "fire",
                "conducted_by": "Dina3332",
                "scenario": "Board drill3332",
                "assembly_point": "Gate A3332",
                "evacuation_seconds": "95",
                "expected_headcount": str(expected),
                "accounted_headcount": str(accounted),
                "cadence_days": str(cad),
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,)
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row, drill_id)
        return int(row[0])

    def muster(self, drill_pk: int, name: str, point: str, status: str) -> None:
        self.post_ok(
            f"/drills/{drill_pk}",
            {
                "form": "muster",
                "person_name": name,
                "muster_point": point,
                "status": status,
                "counted_by": "Dina3332",
                "counted_at": "09:42",
            },
        )

    def test_board_totals_and_sites(self) -> None:
        body = self.get_ok("/muster-board?asof=2027-03-10")
        for needle in (
            "sites: 3",
            "with a drill: 2",
            "without a drill: 1",
            "overdue: 1",
            "expected: 17",
            "accounted: 14",
            "missing: 3",
            "accounted share: 82.35%",
            "named accounted: 13",
            "named missing: 2",
            "unnamed gap: 2",
            "North3332",
            "75.00%",
            "2027-03-31",
            "9 days since drill",
            "=Mia3332",
            "Noah3332",
            "South3332",
            "100.00%",
            "overdue by 7 days",
            "East3332",
            "no drill recorded",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Gone3332", body)
        self.assertNotIn("DR-S3-3332", body)

    def test_csv_one_row_per_site(self) -> None:
        body = self.get_ok("/muster-board.csv?asof=2027-03-10")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)  # header + 3 sites
        self.assertIn("'=Mia3332", body)
        for row in rows[1:]:
            self.assertEqual(row[-1], "2027-03-10")

    def test_correction_moves_board_and_empty_undefined(self) -> None:
        self.post_ok(
            f"/drills/{self.north}",
            {
                "form": "muster_correct",
                "entry_id": str(self.entry_pk("Noah3332")),
                "status": "accounted",
                "reason": "found3332",
                "actor": "Dina3332",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/muster-board?asof=2027-03-10")
        self.assertIn("named accounted: 14", body)
        self.assertIn("named missing: 1", body)
        empty = self.get_ok("/muster-board?asof=2026-12-31")
        self.assertIn("accounted share: undefined", empty)
        self.assertNotIn("accounted share: 0", empty)
        bad = self.get_ok("/muster-board?asof=not-a-date")
        self.assertIn("not-a-date", bad)
        self.assertNotIn("expected: 17", bad)


if __name__ == "__main__":
    unittest.main()
