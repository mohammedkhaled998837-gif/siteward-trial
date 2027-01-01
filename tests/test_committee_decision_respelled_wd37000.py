"""Committee attendee/decision respelled is the same record.

Hand calculation first (today 2027-01-11):
- SC-37000, 2027-01-08, chair Dana37000, cadence 30 -> next 2027-02-07.
- Attendee "Mona 37000" present: attendees 1, present 1. Resubmitting
  "mona  37000" absent is refused naming the standing attendee and
  attendees stay 1. A different attendee stands: attendees 2, present 2.
- Decision "Refit guard37000", owner "Omar 37000", due 2027-01-20:
  decisions 1, overdue 0. Resubmitting it respelled with double spaces
  is refused and decisions stay 1. A different decision stands:
  decisions 2. Correcting the second decision's text into the respelled
  first decision is refused and its text stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDecisionRespelledWd37000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site37000",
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
                "meeting_id": "SC-37000",
                "site_id": "1",
                "meeting_date": "2027-01-08",
                "chair": "Dana37000",
                "cadence_days": "30",
                "notes": "January committee37000",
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

    def test_respelled_attendee_and_decision_refused(self) -> None:
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "attendee",
                "name": "Mona 37000",
                "role": "worker rep",
                "present": "present",
            },
        )
        _s, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "attendee",
                "name": "mona  37000",
                "role": "worker rep",
                "present": "absent",
            },
        )
        self.assertIn("Mona 37000", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_attendees"), [(1,)])
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "attendee",
                "name": "Omar37000",
                "role": "foreman",
                "present": "present",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_attendees"), [(2,)])

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "Refit guard37000",
                "owner": "Omar 37000",
                "due_date": "2027-01-20",
            },
        )
        _s, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "refit  guard37000",
                "owner": "omar 37000",
                "due_date": "2027-01-20",
            },
        )
        self.assertIn("already", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_decisions"), [(1,)])
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "Order gloves37000",
                "owner": "Omar 37000",
                "due_date": "2027-01-20",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_decisions"), [(2,)])
        second = int(
            self.sql(
                "SELECT id FROM committee_decisions WHERE decision=?",
                ("Order gloves37000",),
            )[0][0]
        )
        _s, _h, body = self.c.post(
            f"/committee/{self.pk}",
            {
                "form": "correct_decision_text",
                "decision_id": str(second),
                "decision": "refit  guard37000",
                "reason": "typo37000",
            },
        )
        self.assertIn("already", body)
        self.assertEqual(
            self.sql("SELECT decision FROM committee_decisions WHERE id=?", (second,)),
            [("Order gloves37000",)],
        )
        status, _h, body = self.c.request("GET", f"/committee/{self.pk}")
        self.assertTrue(status.startswith("200"))
        self.assertIn("present 2", body)
        self.assertIn("2027-02-07", body)
        self.assertIn("overdue decisions: 0", body)


if __name__ == "__main__":
    unittest.main()
