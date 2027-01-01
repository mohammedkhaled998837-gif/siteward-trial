"""Drill withdrawn under a live converted action (watchdog0900 i4).

Hand calculation BEFORE running (today 2027-01-11):
- Site Alpha0900I4 opened 2026-12-01.
- Drill DR-0900I4 held 2027-01-05, cadence 90: next due
  2027-01-05 + 90 days = 2027-04-05. Expected 20, accounted 20,
  missing 0, evacuation 180 seconds.
- Finding "Exit sign dark0900I4" owner Sara0900I4 due 2027-01-20
  (9 days after today, overdue 0), converted to action #1 due
  2027-01-20: findings 1, actions 1 open, linked.
- Withdraw drill (reason/actor/event_date 2027-01-11): refused
  naming DR-0900I4 and action #1; drill withdrawn stays 0,
  findings 1, action still open, no withdrawn history line.
- Control: second drill DR-0900I4B held 2027-01-06, no converted
  finding; withdraw stands, withdrawn 1, first drill still live.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillWithdrawConvertedWatchdog0900I4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0900I4",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.drill("DR-0900I4", "2027-01-05")
        self.post_ok(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Exit sign dark0900I4",
                "owner": "Sara0900I4",
                "due_date": "2027-01-20",
            },
        )
        conn = sqlite3.connect(self.db)
        finding_id = conn.execute(
            "SELECT id FROM drill_findings WHERE finding='Exit sign dark0900I4'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": str(finding_id),
                "title": "Replace exit sign0900I4",
                "owner": "Sara0900I4",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def drill(self, drill_id: str, drill_date: str) -> None:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": "1",
                "drill_date": drill_date,
                "kind": "fire",
                "conducted_by": "Mona0900I4",
                "scenario": "warehouse fire0900I4",
                "assembly_point": "Gate A0900I4",
                "evacuation_seconds": "180",
                "expected_headcount": "20",
                "accounted_headcount": "20",
                "cadence_days": "90",
                "notes": "",
            },
        )

    def withdraw(self, pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/drills/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0900I4",
                "actor": "Dana0900I4",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def rows(self, sql: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(sql).fetchall()
        finally:
            conn.close()

    def test_withdraw_refused_under_live_converted_action(self) -> None:
        self.assertEqual(
            self.rows("SELECT withdrawn FROM emergency_drills WHERE id=1"), [(0,)]
        )
        self.assertEqual(self.rows("SELECT COUNT(*) FROM drill_findings"), [(1,)])
        self.assertEqual(
            self.rows("SELECT status, due_date FROM actions"), [("open", "2027-01-20")]
        )

        status, body = self.withdraw(1)
        self.assertFalse(status.startswith("303"), (status, body[-300:]))
        self.assertIn("DR-0900I4", body)
        self.assertIn("action #1", body)
        self.assertEqual(
            self.rows(
                "SELECT withdrawn, correction_note FROM emergency_drills WHERE id=1"
            ),
            [(0, "")],
        )
        self.assertEqual(
            self.rows("SELECT status FROM actions WHERE id=1"), [("open",)]
        )

        self.drill("DR-0900I4B", "2027-01-06")
        status, body = self.withdraw(2)
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(
            self.rows("SELECT id, withdrawn FROM emergency_drills ORDER BY id"),
            [(1, 0), (2, 1)],
        )


if __name__ == "__main__":
    unittest.main()
