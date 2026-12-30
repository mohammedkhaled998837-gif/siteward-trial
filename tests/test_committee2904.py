"""Safety committee meetings: attendees, decisions linked to
corrective actions, overdue decisions, export.

Hand calculation first (today 2027-01-11):
- SC-2904, 2027-01-05, cadence 30 days entered by the manager
  -> next meeting due 2027-02-04, not overdue.
- Attendees A/B/D present, C absent -> present 3, absent 1.
- Decisions: D1 due 2027-01-08 converted (action open) overdue;
  D2 due 2027-01-20 unconverted not overdue; D3 due 2027-01-09
  unconverted overdue. Decisions 3, linked 1, overdue 2.
- Reconverting D1 is refused; actions stay 1.
- Export for the meeting: header + 3 decision rows.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Committee2904Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2904",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def create_meeting(self) -> int:
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-2904",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina2904",
                "cadence_days": "30",
                "notes": "January committee",
            },
        )
        return int(self.sql("SELECT id FROM committee_meetings")[0][0])

    def test_meeting_attendees_decisions_overdue_export(self) -> None:
        pk = self.create_meeting()
        for name, role, present in (
            ("A2904", "worker rep", "present"),
            ("B2904", "foreman", "present"),
            ("C2904", "worker rep", "absent"),
            ("D2904", "safety manager", "present"),
        ):
            self.post_ok(
                f"/committee/{pk}",
                {"form": "attendee", "name": name, "role": role, "present": present},
            )
        decisions = {}
        for text, owner, due in (
            ("Refit guard", "Omar2904", "2027-01-08"),
            ("Order gloves", "Lina2904", "2027-01-20"),
            ("=cmd paint lines", "Omar2904", "2027-01-09"),
        ):
            self.post_ok(
                f"/committee/{pk}",
                {"form": "decision", "decision": text, "owner": owner, "due_date": due},
            )
            decisions[text] = int(
                self.sql(
                    "SELECT id FROM committee_decisions WHERE decision=?", (text,)
                )[0][0]
            )
        self.post_ok(
            f"/committee/{pk}",
            {
                "form": "convert",
                "decision_id": str(decisions["Refit guard"]),
                "title": "Refit guard",
                "owner": "Omar2904",
                "due_date": "2027-01-08",
            },
        )
        body = self.get_ok(f"/committee/{pk}")
        self.assertIn("present 3", body)
        self.assertIn("absent 1", body)
        self.assertIn("2027-02-04", body)
        self.assertIn("overdue decisions: 2", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM committee_decisions WHERE action_id IS NOT NULL"
            ),
            [(1,)],
        )
        # Converting the same decision again is refused by name.
        _status, _h, body = self.c.post(
            f"/committee/{pk}",
            {
                "form": "convert",
                "decision_id": str(decisions["Refit guard"]),
                "title": "Refit guard again",
                "owner": "Omar2904",
                "due_date": "2027-01-08",
            },
        )
        self.assertIn("already", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(1,)])
        # List shows the same hand counts.
        body = self.get_ok("/committee")
        self.assertIn("SC-2904", body)
        self.assertIn("overdue decisions: 2", body)
        # Export: header + 3 rows, formula cell escaped.
        body = self.get_ok(f"/committee/{pk}.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        flat = [c for row in rows for c in row]
        self.assertIn("'=cmd paint lines", flat)
        self.assertIn("2027-02-04", flat)

    def test_refusals_name_the_problem_and_save_nothing(self) -> None:
        pk = self.create_meeting()
        # Same meeting ID again, different case.
        __status, _h, body = self.c.post(
            "/committee",
            {
                "meeting_id": "sc-2904",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dina2904",
                "cadence_days": "30",
            },
        )
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_meetings"), [(1,)])
        # Cadence is manager-entered: blank / zero / text refused.
        for cadence in ("", "0", "monthly"):
            _status, _h, body = self.c.post(
                "/committee",
                {
                    "meeting_id": "SC-X2904",
                    "site_id": "1",
                    "meeting_date": "2027-01-06",
                    "chair": "Dina2904",
                    "cadence_days": cadence,
                },
            )
            self.assertIn("cadence_days", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_meetings"), [(1,)])
        # Attendee present/absent is chosen, never preselected;
        # same name twice refused.
        self.post_ok(
            f"/committee/{pk}",
            {"form": "attendee", "name": "A2904", "role": "rep", "present": "present"},
        )
        for fields in (
            {"form": "attendee", "name": "E2904", "role": "rep", "present": ""},
            {"form": "attendee", "name": "a2904", "role": "rep", "present": "absent"},
        ):
            _status, _h, body = self.c.post(f"/committee/{pk}", fields)
            self.assertTrue("present" in body or "already" in body, body[-400:])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_attendees"), [(1,)])
        # Withdraw with reason leaves counts; conversion refused;
        # restore brings it back.
        self.post_ok(
            f"/committee/{pk}",
            {
                "form": "decision",
                "decision": "Fix rail",
                "owner": "O2904",
                "due_date": "2027-01-08",
            },
        )
        dec = int(self.sql("SELECT id FROM committee_decisions")[0][0])
        self.post_ok(
            f"/committee/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Dina2904",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/committee")
        self.assertIn("overdue decisions: 0", body)
        _status, _h, body = self.c.post(
            f"/committee/{pk}",
            {
                "form": "convert",
                "decision_id": str(dec),
                "title": "Fix rail",
                "owner": "O2904",
                "due_date": "2027-01-08",
            },
        )
        self.assertIn("withdrawn", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        self.post_ok(
            f"/committee/{pk}",
            {
                "form": "restore",
                "reason": "it was the only one",
                "actor": "Dina2904",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/committee")
        self.assertIn("overdue decisions: 1", body)

    def test_huge_cadence_refused_by_name_nothing_saved(self) -> None:
        status, _h, body = self.c.post(
            "/committee",
            {
                "meeting_id": "SC-BIG2904",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina2904",
                "cadence_days": "99999999999999999999",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("cadence_days", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_meetings"), [(0,)])
        self.get_ok("/committee")


if __name__ == "__main__":
    unittest.main()
