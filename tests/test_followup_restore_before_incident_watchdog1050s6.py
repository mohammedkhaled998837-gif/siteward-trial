"""Restoring a follow-up due/done before its incident is refused.

Hand expectation (today 2027-01-11, incident 2027-01-06):
- FU-1050S6A open due 2027-01-09 (overdue 2 days); FU-1050S6B
  done 2027-01-08, due 2027-01-20. Live 2, open 1, done 1,
  overdue 1.
- Withdraw both (live 0), edit incident_date to 2027-01-10:
  stands, no live item stranded.
- Restore A refused naming due 2027-01-09 before incident
  2027-01-10; restore B refused naming done 2027-01-08 before
  incident 2027-01-10; both stay withdrawn, live 0.
- Edit incident_date back to 2027-01-06, restore both stands:
  live 2, overdue 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupRestoreBeforeIncidentTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co1050S6",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1050S6",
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
        self.incident = {
            "employee_name": "Worker1050S6",
            "site_id": "1",
            "incident_date": "2027-01-06",
            "location": "Bay 2",
            "description": "Fell from ladder1050S6",
            "body_part": "ankle",
            "object_substance": "Ladder",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "1",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        status, _h, body = self.c.post("/incidents/new", self.incident)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        for fields in (
            {
                "followup_id": "FU-1050S6A",
                "incident_id": "1",
                "item": "Replace guard1050S6",
                "owner": "Omar1050S6",
                "due_date": "2027-01-09",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
            {
                "followup_id": "FU-1050S6B",
                "incident_id": "1",
                "item": "Photograph bay1050S6",
                "owner": "Mona1050S6",
                "due_date": "2027-01-20",
                "status": "done",
                "done_date": "2027-01-08",
                "done_by": "Mona1050S6",
                "evidence_note": "photo filed1050S6",
                "notes": "",
            },
        ):
            status, _h, body = self.c.post("/incident-followups", fields)
            self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def act(self, pk: int, form: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/incident-followups/{pk}",
            {
                "form": form,
                "reason": "paperwork1050S6",
                "actor": "Mona1050S6",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_restore_before_corrected_incident_refused(self) -> None:
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 2", str(page))
        self.assertIn("overdue: 1", str(page))
        for pk in (1, 2):
            status, body = self.act(pk, "withdraw")
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 0", str(page))

        status, _h, body = self.c.post(
            "/incidents/1/edit", dict(self.incident, incident_date="2027-01-10")
        )
        self.assertTrue(status.startswith("303"), (status, str(body)[-400:]))

        _status, body = self.act(1, "restore")
        self.assertIn("FU-1050S6A", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2027-01-10", body)
        self.assertIn("before the incident", body)
        _status, body = self.act(2, "restore")
        self.assertIn("FU-1050S6B", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("2027-01-10", body)
        self.assertIn("before the incident", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM incident_followups ORDER BY id"),
            [(1,), (1,)],
        )
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 0", str(page))

        status, _h, body = self.c.post(
            "/incidents/1/edit", dict(self.incident, incident_date="2027-01-06")
        )
        self.assertTrue(status.startswith("303"), (status, str(body)[-400:]))
        for pk in (1, 2):
            status, body = self.act(pk, "restore")
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT withdrawn FROM incident_followups ORDER BY id"),
            [(0,), (0,)],
        )
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 2", str(page))
        self.assertIn("overdue: 1", str(page))
