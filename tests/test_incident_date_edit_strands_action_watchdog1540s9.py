"""Editing an incident date cannot strand its linked actions.

Hand numbers first (site Alpha1540S9 opened 2026-12-01):
- Incident 2027-01-06, 1 day away. On 2027-01-07 two corrective
  actions answering it are recorded: Guard1540S9 due 2027-01-08
  stays open, Photo1540S9 due 2027-01-20 is closed 2027-01-08
  with evidence. On 2027-01-11: open 1, closed 1, the open one
  overdue by 3 days (2027-01-08 to 2027-01-11).
- Editing the incident date to 2027-01-09 would leave Guard1540S9
  due 2027-01-08 and Photo1540S9 closed 2027-01-08, both before
  the incident they answer -- the state action entry and action
  correction refuse. It is refused naming both actions and both
  dates; the incident stays 2027-01-06, actions unchanged.
- Editing to 2027-01-08 stands: due and closed on the incident
  day itself.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentDateEditStrandsActionWatchdog1540s9Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 7)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co1540S9",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1540S9",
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
        self.incident = {
            "employee_name": "Worker1540S9",
            "site_id": "1",
            "incident_date": "2027-01-06",
            "location": "Bay 2",
            "description": "Fell from ladder1540s9",
            "body_part": "ankle",
            "object_substance": "Ladder",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "1",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        self.post_ok("/incidents/new", self.incident)
        self.post_ok(
            "/actions/new",
            {
                "title": "Guard1540S9",
                "site_id": "1",
                "owner": "Omar1540S9",
                "due_date": "2027-01-08",
                "incident_id": "1",
            },
        )
        self.post_ok(
            "/actions/new",
            {
                "title": "Photo1540S9",
                "site_id": "1",
                "owner": "Mona1540S9",
                "due_date": "2027-01-20",
                "incident_id": "1",
            },
        )
        self.today = date(2027, 1, 8)
        self.post_ok(
            "/actions/2",
            {
                "form": "close",
                "evidence_note": "photo filed1540s9",
                "verified_by": "Mona1540S9",
            },
        )
        self.today = date(2027, 1, 11)
        self.assertEqual(
            self.sql(
                "SELECT title, due_date, status, closed_date FROM actions ORDER BY id"
            ),
            [
                ("Guard1540S9", "2027-01-08", "open", ""),
                ("Photo1540S9", "2027-01-20", "closed", "2027-01-08"),
            ],
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(
            status.startswith(("200", "303")), (path, status, str(body)[-400:])
        )
        return str(body)

    def test_incident_date_edit_stranding_actions_refused(self) -> None:
        status, _h, body = self.c.post(
            "/incidents/1/edit", dict(self.incident, incident_date="2027-01-09")
        )
        body = str(body)
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("Guard1540S9", body)
        self.assertIn("Photo1540S9", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(
            self.sql("SELECT incident_date FROM incidents WHERE id=1"),
            [("2027-01-06",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT title, due_date, status, closed_date FROM actions ORDER BY id"
            ),
            [
                ("Guard1540S9", "2027-01-08", "open", ""),
                ("Photo1540S9", "2027-01-20", "closed", "2027-01-08"),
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


if __name__ == "__main__":
    unittest.main()
