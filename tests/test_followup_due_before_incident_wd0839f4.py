"""A follow-up due date cannot precede its incident.

Hand expectation (today 2027-01-11, incident 2027-01-06):
- Create open item due 2027-01-05 (one day before the incident)
  is refused naming both dates; nothing is stored (live 0).
- Create due 2027-01-20 stands: live 1, open 1, overdue 0.
- Correct due to 2026-12-20 (before the incident) is refused
  naming both dates; due stays 2027-01-20, no history written.
- Correct due to 2027-01-09 stands: overdue 1 (2 days past due
  on 2027-01-11), history names 2027-01-20 -> 2027-01-09 once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupDueBeforeIncidentTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0839F4",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker0839F4", 1, "2027-01-06", "Fell from ladder", "C-0839F4"),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, due: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/incident-followups",
            {
                "followup_id": "FU-0839F4A",
                "incident_id": "1",
                "item": "Replace guard0839F4",
                "owner": "Omar0839F4",
                "due_date": due,
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
        )
        return status, str(body)

    def correct(self, pk: int, due: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/incident-followups/{pk}",
            {
                "form": "correct",
                "item": "Replace guard0839F4",
                "owner": "Omar0839F4",
                "due_date": due,
                "reason": "plan date0839F4",
                "actor": "Mona0839F4",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_due_before_incident_refused_create_and_correct(self) -> None:
        _status, body = self.create("2027-01-05")
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertIn("before the incident", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incident_followups"), [(0,)])

        status, _body = self.create("2027-01-20")
        self.assertTrue(status.startswith("303"), status)
        pk = int(
            self.sql(
                "SELECT id FROM incident_followups WHERE followup_id='FU-0839F4A'"
            )[0][0]
        )
        _status, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 1", str(page))
        self.assertIn("overdue: 0", str(page))

        _status, body = self.correct(pk, "2026-12-20")
        self.assertIn("2026-12-20", body)
        self.assertIn("2027-01-06", body)
        self.assertIn("before the incident", body)
        self.assertEqual(
            self.sql(
                "SELECT due_date, correction_note FROM incident_followups "
                f"WHERE id={pk}"
            ),
            [("2027-01-20", "")],
        )

        status, _body = self.correct(pk, "2027-01-09")
        self.assertTrue(status.startswith("303"), status)
        rows = self.sql(
            f"SELECT due_date, correction_note FROM incident_followups WHERE id={pk}"
        )
        self.assertEqual(rows[0][0], "2027-01-09")
        self.assertEqual(str(rows[0][1]).count("2027-01-20 -> 2027-01-09"), 1)
        _status, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("overdue: 1", str(page))
