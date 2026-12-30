"""Drill board: latest live drill per site at an entered date.

Hand calculation first (29 CFR 1926.35(b)(3) procedures to account
for all employees after evacuation, (e) training and review; that
text sets no drill frequency and no evacuation-time target, so the
cadence stays the one entered per drill and the board is read at a
date the manager enters), as of 2027-02-10:
- Site A3363: old drill 2026-12-01 cadence 30 (superseded), latest
  2027-01-01 fire, evacuation 240 seconds, expected 10, accounted 9,
  missing 1, accounted share 9/10 = 90.00%, cadence 30, next due
  2027-01-31, overdue 10 days. Findings due 2027-01-05 (open,
  overdue) and 2027-03-01 (open): open 2, overdue 1.
- Site B3363: latest 2027-01-11, evacuation 180 seconds, expected 5,
  accounted 5, missing 0, share 100.00%, cadence 30, next due
  2027-02-10, due today.
- Site C3363: no drill, no live drill, share undefined.
- Site =D3363: one withdrawn drill only, no live drill, withdrawn 1.
Totals: sites 4, with live drill 2, no live drill 2, overdue 1,
due today 1, in date 0, live drills 3, withdrawn 1,
open findings 2, overdue findings 1.
CSV: header + 4 rows (one per site), asof in every row, the
formula-leading site escaped.
Recording a new A3363 drill on 2027-02-09 cadence 30 (due
2027-03-11) moves the board: A in date, overdue sites 0.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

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
ASOF = "2027-02-10"


class DrillBoard3363Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3363", "Site B3363", "Site C3363", "=D3363"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.drill("DR-A0-3363", "1", "2026-12-01", "300", "8", "8")
        self.drill("DR-A1-3363", "1", "2027-01-01", "240", "10", "9")
        self.drill("DR-B1-3363", "2", "2027-01-11", "180", "5", "5")
        self.drill("DR-D1-3363", "4", "2027-01-05", "200", "4", "4")
        latest_a = self.drill_pk("DR-A1-3363")
        for finding, due in (
            ("Fix sign3363", "2027-01-05"),
            ("Paint line3363", "2027-03-01"),
        ):
            self.post_ok(
                f"/drills/{latest_a}",
                {
                    "form": "finding",
                    "finding": finding,
                    "owner": "Nadia3363",
                    "due_date": due,
                },
            )
        self.post_ok(
            f"/drills/{self.drill_pk('DR-D1-3363')}",
            {
                "form": "withdraw",
                "reason": "Wrong site3363",
                "actor": "Dina3363",
                "event_date": "2027-01-06",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def drill(
        self,
        drill_id: str,
        site: str,
        day: str,
        seconds: str,
        expected: str,
        accounted: str,
    ) -> None:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site,
                "drill_date": day,
                "kind": "fire",
                "conducted_by": "Dina3363",
                "scenario": "Scenario3363",
                "assembly_point": "Gate A3363",
                "evacuation_seconds": seconds,
                "expected_headcount": expected,
                "accounted_headcount": accounted,
                "cadence_days": "30",
                "notes": "",
            },
        )

    def drill_pk(self, drill_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM emergency_drills WHERE drill_id=?", (drill_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/drill-board?asof={ASOF}")
        self.assertIn("Drill board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("with live drill: 2", body)
        self.assertIn("no live drill: 2", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("in date: 0", body)
        self.assertIn("live drills: 3", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("open findings: 2", body)
        self.assertIn("overdue findings: 1", body)
        self.assertIn("DR-A1-3363", body)
        self.assertIn("2027-01-31", body)
        self.assertIn("overdue 10 days", body)
        self.assertIn("90.00%", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3363", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/drill-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3363", flat)
        self.assertIn("90.00%", flat)

        self.drill("DR-A2-3363", "1", "2027-02-09", "210", "10", "10")
        body = self.get_ok(f"/drill-board?asof={ASOF}")
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("2027-03-11", body)

    def test_later_drills_enter_no_count(self) -> None:
        # Read at 2027-01-03, before B's drill (2027-01-11) and
        # D's withdrawn drill (2027-01-05): only A has a live
        # drill by then (old + latest = 2 live, due 2027-01-31,
        # in date), withdrawn 0, A's findings open 2 overdue 0.
        body = self.get_ok("/drill-board?asof=2027-01-03")
        self.assertIn("with live drill: 1", body)
        self.assertIn("no live drill: 3", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("live drills: 2", body)
        self.assertIn("withdrawn: 0", body)
        self.assertIn("open findings: 2", body)
        self.assertIn("overdue findings: 0", body)
        self.assertNotIn("DR-B1-3363", body)

    def test_no_asof_no_counts_and_bad_asof_named(self) -> None:
        body = self.get_ok("/drill-board")
        self.assertIn("Drill board", body)
        self.assertIn("no live drill: 2", body)
        self.assertNotIn("overdue: 1", body)
        _status, _h, body = self.c.request("GET", "/drill-board.csv")
        self.assertIn("asof is empty", str(body))
        body = self.get_ok("/drill-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("overdue: 1", body)
