"""Committee meeting withdrawn under a live converted action is refused.

Hand calculation first (today 2027-01-11):
- Site Alpha0900I2 opened 2026-12-01.
- Meeting MTG-0900I2 held 2027-01-06, chair Mona0900I2, cadence 30:
  next due 2027-01-06 + 30 days = 2027-02-05.
- Decision "Fit guardrails0900I2", owner Omar0900I2, due 2027-01-20
  (9 days after today, overdue 0), converted to action #1 due
  2027-01-20: decisions 1, actions 1 open, linked.
- Withdraw the meeting: refused naming MTG-0900I2 and action #1;
  meeting withdrawn stays 0, decisions 1, action still open, and no
  withdrawn audit line is recorded.
- Control: meeting MTG-0900I2B held 2027-01-07 with no converted
  decision withdraws cleanly; the first meeting stays live.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeWithdrawConvertedWatchdog0900I2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0900I2",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.pk = self.meeting("MTG-0900I2", "2027-01-06")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def meeting(self, meeting_id: str, meeting_date: str) -> int:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": "1",
                "meeting_date": meeting_date,
                "chair": "Mona0900I2",
                "cadence_days": "30",
                "notes": "January committee0900i2",
            },
        )
        return int(
            self.sql(
                "SELECT id FROM committee_meetings WHERE meeting_id=?", (meeting_id,)
            )[0][0]
        )

    def withdraw(self, pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/committee/{pk}",
            {
                "form": "withdraw",
                "reason": "recorded twice0900i2",
                "actor": "Mona0900I2",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_withdraw_under_live_converted_action_refused(self) -> None:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "Fit guardrails0900I2",
                "owner": "Omar0900I2",
                "due_date": "2027-01-20",
            },
        )
        decision_pk = int(self.sql("SELECT id FROM committee_decisions")[0][0])
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(decision_pk),
                "title": "Fit guardrails0900I2",
                "owner": "Omar0900I2",
                "due_date": "2027-01-20",
            },
        )
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])

        _status, body = self.withdraw(self.pk)
        self.assertIn("MTG-0900I2", body)
        self.assertIn("action #1", body)
        self.assertIn("stay linked", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM committee_meetings WHERE id=?", (self.pk,)),
            [(0,)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_decisions"), [(1,)])
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='committee_meeting' "
                "AND entity_id=? AND event='withdrawn'",
                (self.pk,),
            ),
            [(0,)],
        )

        control_pk = self.meeting("MTG-0900I2B", "2027-01-07")
        status, _body = self.withdraw(control_pk)
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM committee_meetings WHERE id=?", (control_pk,)
            ),
            [(1,)],
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM committee_meetings WHERE id=?", (self.pk,)),
            [(0,)],
        )
