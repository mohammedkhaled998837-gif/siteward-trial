"""Committee decision/action due before its meeting is refused.

Hand calculation first (today 2027-01-11):
- Meeting MTG-0839F2 held 2027-01-06, chair Mona0839F2, cadence 30.
- Decision "Fit guardrails0839F2", owner Omar0839F2, due 2027-01-05
  (1 day before the meeting): refused naming both dates, decisions 0.
- Same decision due 2027-01-20: stands, decisions 1, overdue 0.
- Convert to an action due 2026-12-20 (before the meeting): refused
  naming both dates, actions 0, decision not linked.
- Convert due 2027-01-20: stands, actions 1, decision linked once;
  converting again is refused as already converted, actions stay 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDecisionDueBeforeMeetingWd0839F2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0839F2",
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
        self.post_ok(
            "/committee",
            {
                "meeting_id": "MTG-0839F2",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Mona0839F2",
                "cadence_days": "30",
                "notes": "January committee0839f2",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])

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

    def test_decision_and_convert_due_before_meeting_refused(self) -> None:
        _s, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "Fit guardrails0839F2",
                "owner": "Omar0839F2",
                "due_date": "2027-01-05",
            },
        )
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertIn("before the meeting", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_decisions"), [(0,)])

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "Fit guardrails0839F2",
                "owner": "Omar0839F2",
                "due_date": "2027-01-20",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_decisions"), [(1,)])
        decision_pk = int(self.sql("SELECT id FROM committee_decisions")[0][0])

        _s, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(decision_pk),
                "title": "Fit guardrails0839F2",
                "owner": "Omar0839F2",
                "due_date": "2026-12-20",
            },
        )
        self.assertIn("2026-12-20", body)
        self.assertIn("2027-01-06", body)
        self.assertIn("before the meeting", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        self.assertEqual(
            self.sql("SELECT action_id FROM committee_decisions"), [(None,)]
        )

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(decision_pk),
                "title": "Fit guardrails0839F2",
                "owner": "Omar0839F2",
                "due_date": "2027-01-20",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.assertEqual(self.sql("SELECT due_date FROM actions"), [("2027-01-20",)])

        _s, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(decision_pk),
                "title": "Fit guardrails0839F2 again",
                "owner": "Omar0839F2",
                "due_date": "2027-01-27",
            },
        )
        self.assertIn("already converted", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
