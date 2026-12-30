"""Incident follow-up register: manager-entered items per incident,
owner and due date entered, done only with evidence.

Hand calculation first (today 2027-01-11), one incident, 4 items:
- FU-1 due 2027-01-09 open: overdue by 2 days.
- FU-2 due 2027-01-15 open.
- FU-3 due 2027-01-20 done 2027-01-10 with evidence.
- FU-4 due 2027-01-11 open: due today, not overdue.
Live 4, open 3, done 1, overdue 1, done 25.00%.
Complete FU-1 with evidence: open 2, done 2, overdue 0, 50.00%.
Reopen FU-3 with reason: open 3, done 1, overdue 0, 25.00%.
Withdraw FU-2: live 3, open 2, done 1, 33.33%. Restore: live 4.
Duplicate ID (any letter case), duplicate live item on the same
incident, blank owner, unchosen status, done without evidence,
open carrying done fields and an unknown incident are refused by
name and save nothing. CSV: header + 4 rows, formula cells escaped.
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


class IncidentFollowup3170Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site3170",
                "street_address": "3 Ladder Way",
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
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker3170", 1, "2027-01-06", "Fell from ladder3170", "C-3170"),
        )
        conn.commit()
        conn.close()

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

    def create(self, **over: str) -> str:
        fields = {
            "followup_id": "FU-1",
            "incident_id": "1",
            "item": "Witness statements3170",
            "owner": "Owner3170",
            "due_date": "2027-01-09",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        return self.post_ok("/incident-followups", fields)

    def test_followup_week(self) -> None:
        body = self.get_ok("/incident-followups")
        self.assertIn("done percent: undefined", body)
        self.create()
        self.create(
            followup_id="FU-2", item="Root cause review3170", due_date="2027-01-15"
        )
        self.create(
            followup_id="FU-3",
            item="Insurer notified3170",
            due_date="2027-01-20",
            status="done",
            done_date="2027-01-10",
            done_by="Owner3170",
            evidence_note="Claim ref3170 filed",
        )
        self.create(followup_id="FU-4", item="=Retrain crew3170", due_date="2027-01-11")
        body = self.get_ok("/incident-followups")
        for text in (
            "Live follow-ups: 4",
            "open: 3",
            "done: 1",
            "overdue: 1",
            "done percent: 25.00%",
            "FU-1",
            "2 days overdue",
            "due today",
            "C-3170",
        ):
            self.assertIn(text, body)
        # Refusals save nothing.
        for over in (
            {"followup_id": "fu-1", "item": "Other3170"},
            {"followup_id": "FU-9", "item": "witness statements3170"},
            {"followup_id": "FU-9", "item": "X3170", "owner": ""},
            {"followup_id": "FU-9", "item": "X3170", "status": ""},
            {
                "followup_id": "FU-9",
                "item": "X3170",
                "status": "done",
                "done_date": "2027-01-10",
                "done_by": "Owner3170",
                "evidence_note": "",
            },
            {"followup_id": "FU-9", "item": "X3170", "evidence_note": "early"},
            {"followup_id": "FU-9", "item": "X3170", "incident_id": "99"},
        ):
            self.create(**over)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incident_followups"), [(4,)])
        # Complete FU-1 with evidence; without evidence refused.
        pk1 = self.sql("SELECT id FROM incident_followups WHERE followup_id='FU-1'")[0][
            0
        ]
        self.post_ok(
            f"/incident-followups/{pk1}",
            {
                "form": "complete",
                "done_date": "2027-01-11",
                "done_by": "Owner3170",
                "evidence_note": "",
            },
        )
        body = self.get_ok("/incident-followups")
        self.assertIn("done percent: 25.00%", body)
        self.post_ok(
            f"/incident-followups/{pk1}",
            {
                "form": "complete",
                "done_date": "2027-01-11",
                "done_by": "Owner3170",
                "evidence_note": "Statements signed3170",
            },
        )
        body = self.get_ok("/incident-followups")
        for text in ("open: 2", "done: 2", "overdue: 0", "done percent: 50.00%"):
            self.assertIn(text, body)
        # Reopen FU-3 with reason.
        pk3 = self.sql("SELECT id FROM incident_followups WHERE followup_id='FU-3'")[0][
            0
        ]
        self.post_ok(
            f"/incident-followups/{pk3}",
            {
                "form": "reopen",
                "reason": "Insurer asked more3170",
                "actor": "Owner3170",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/incident-followups")
        for text in ("open: 3", "done: 1", "done percent: 25.00%"):
            self.assertIn(text, body)
        # Withdraw FU-2, restore it.
        pk2 = self.sql("SELECT id FROM incident_followups WHERE followup_id='FU-2'")[0][
            0
        ]
        self.post_ok(
            f"/incident-followups/{pk2}",
            {
                "form": "withdraw",
                "reason": "Covered elsewhere3170",
                "actor": "Owner3170",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 3", "done percent: 33.33%"):
            self.assertIn(text, body)
        self.post_ok(
            f"/incident-followups/{pk2}",
            {
                "form": "restore",
                "reason": "Needed again3170",
                "actor": "Owner3170",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok("/incident-followups")
        self.assertIn("Live follow-ups: 4", body)
        # Correct FU-4 due date with reason, old -> new visible.
        pk4 = self.sql("SELECT id FROM incident_followups WHERE followup_id='FU-4'")[0][
            0
        ]
        self.post_ok(
            f"/incident-followups/{pk4}",
            {
                "form": "correct",
                "item": "=Retrain crew3170",
                "owner": "Owner3170",
                "due_date": "2027-01-18",
                "reason": "Trainer booked3170",
                "actor": "Owner3170",
                "event_date": "2027-01-11",
            },
        )
        body = self.get_ok(f"/incident-followups/{pk4}")
        self.assertIn("2027-01-11 -&gt; 2027-01-18", body)
        # CSV export.
        status, _h, raw = self.c.request("GET", "/incident-followups.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(raw))))
        self.assertEqual(len(rows), 5)
        flat = [c for row in rows for c in row]
        self.assertIn("'=Retrain crew3170", flat)
        self.assertIn("Statements signed3170", flat)


if __name__ == "__main__":
    unittest.main()
