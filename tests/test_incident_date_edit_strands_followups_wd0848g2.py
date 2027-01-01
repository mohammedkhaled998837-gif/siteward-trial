"""Editing an incident date cannot strand its live follow-ups.

Hand expectation (today 2027-01-11, incident 2027-01-06):
- FU-0848G2A open due 2027-01-09: overdue 2 days on 2027-01-11.
- FU-0848G2B done 2027-01-08, due 2027-01-20, with evidence.
  Live 2, open 1, done 1, overdue 1.
- Edit incident_date to 2027-01-10 is refused naming FU-0848G2A
  due 2027-01-09 and FU-0848G2B done 2027-01-08, both before the
  incident date 2027-01-10; the incident stays 2027-01-06 and
  the follow-ups are unchanged.
- Edit incident_date to 2027-01-08 stands: due 2027-01-09 is
  after it and done 2027-01-08 is on the incident day itself.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentDateEditStrandsFollowupsTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co0848G2",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0848G2",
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
            "employee_name": "Worker0848G2",
            "site_id": "1",
            "incident_date": "2027-01-06",
            "location": "Bay 2",
            "description": "Fell from ladder0848G2",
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
                "followup_id": "FU-0848G2A",
                "incident_id": "1",
                "item": "Replace guard0848G2",
                "owner": "Omar0848G2",
                "due_date": "2027-01-09",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
            {
                "followup_id": "FU-0848G2B",
                "incident_id": "1",
                "item": "Photograph bay0848G2",
                "owner": "Mona0848G2",
                "due_date": "2027-01-20",
                "status": "done",
                "done_date": "2027-01-08",
                "done_by": "Mona0848G2",
                "evidence_note": "photo filed0848G2",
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

    def test_incident_date_edit_stranding_followups_refused(self) -> None:
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 2", str(page))
        self.assertIn("overdue: 1", str(page))

        _status, _h, body = self.c.post(
            "/incidents/1/edit", dict(self.incident, incident_date="2027-01-10")
        )
        body = str(body)
        self.assertIn("FU-0848G2A", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("FU-0848G2B", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("2027-01-10", body)
        self.assertIn("before the incident", body)
        self.assertEqual(
            self.sql("SELECT incident_date FROM incidents WHERE id=1"),
            [("2027-01-06",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT followup_id, due_date, status, done_date "
                "FROM incident_followups ORDER BY followup_id"
            ),
            [
                ("FU-0848G2A", "2027-01-09", "open", ""),
                ("FU-0848G2B", "2027-01-20", "done", "2027-01-08"),
            ],
        )

        status, _h, body = self.c.post(
            "/incidents/1/edit", dict(self.incident, incident_date="2027-01-08")
        )
        self.assertTrue(status.startswith("303"), (status, str(body)[-400:]))
        self.assertEqual(
            self.sql("SELECT incident_date FROM incidents WHERE id=1"),
            [("2027-01-08",)],
        )
        _s, _h, page = self.c.request("GET", "/incident-followups")
        self.assertIn("Live follow-ups: 2", str(page))
        self.assertIn("overdue: 1", str(page))
