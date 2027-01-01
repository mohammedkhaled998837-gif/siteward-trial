"""Drill-converted action edited due before the drill (watchdog0905 j4).

Hand calculation BEFORE running (today 2027-01-11):
- Site Alpha0905J4 opened 2026-12-01.
- Drill DR-0905J4 held 2027-01-05, cadence 90: next due
  2027-01-05 + 90 days = 2027-04-05. Expected 20, accounted 20.
- Finding "Exit sign dark0905J4" owner Sara0905J4 due 2027-01-20,
  converted to action #1 due 2027-01-20: findings 1, actions 1
  open, overdue 0.
- Edit action #1 due to 2027-01-04 (1 day before the drill):
  refused naming DR-0905J4, 2027-01-05 and 2027-01-04; due stays
  2027-01-20.
- Control: edit due to 2027-01-05 (drill day) stands, then to
  2027-01-21 stands. Final due 2027-01-21, open 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillActionEditDueWatchdog0905J4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0905J4",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-0905J4",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona0905J4",
                "scenario": "warehouse fire0905J4",
                "assembly_point": "Gate A0905J4",
                "evacuation_seconds": "180",
                "expected_headcount": "20",
                "accounted_headcount": "20",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.post_ok(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Exit sign dark0905J4",
                "owner": "Sara0905J4",
                "due_date": "2027-01-20",
            },
        )
        finding_id = self.rows("SELECT id FROM drill_findings")[0][0]
        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": str(finding_id),
                "title": "Replace exit sign0905J4",
                "owner": "Sara0905J4",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def rows(self, sql: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def edit_due(self, due: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/actions/1/edit",
            {
                "title": "Replace exit sign0905J4",
                "owner": "Sara0905J4",
                "due_date": due,
                "site_id": "1",
            },
        )
        return str(status), str(body)

    def test_edit_due_before_drill_refused(self) -> None:
        self.assertEqual(
            self.rows("SELECT status, due_date FROM actions"),
            [("open", "2027-01-20")],
        )
        status, body = self.edit_due("2027-01-04")
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn("DR-0905J4", body)
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-04", body)
        self.assertEqual(
            self.rows("SELECT status, due_date FROM actions"),
            [("open", "2027-01-20")],
        )

        status, body = self.edit_due("2027-01-05")
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(self.rows("SELECT due_date FROM actions"), [("2027-01-05",)])
        status, body = self.edit_due("2027-01-21")
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(
            self.rows("SELECT status, due_date FROM actions"),
            [("open", "2027-01-21")],
        )


if __name__ == "__main__":
    unittest.main()
