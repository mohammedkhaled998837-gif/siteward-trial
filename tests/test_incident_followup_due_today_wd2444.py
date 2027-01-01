"""Incident follow-up due today stays named on Today.

Hand first, today 2027-01-11, incident C-2444 on 2027-01-05:
- FU-2444 witness statements, owner Nadia2444, due 2027-01-11
  open -> due today, named before it is overdue.
- FU2-2444 root-cause review, owner Omar2444, due 2027-01-12
  open -> absent.
- FU3-2444 insurer notified, due 2027-01-10 open -> 1 day
  overdue, named as overdue only.
Completing FU-2444 with evidence clears only it; FU3-2444
stays named.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentFollowupDueTodayWd2444Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site2444",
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
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker2444", 1, "2027-01-05", "Fell from ladder2444", "C-2444"),
        )
        conn.commit()
        conn.close()
        self.create()
        self.create(
            followup_id="FU2-2444",
            item="Root cause review2444",
            owner="Omar2444",
            due_date="2027-01-12",
        )
        self.create(
            followup_id="FU3-2444",
            item="Insurer notified2444",
            owner="Omar2444",
            due_date="2027-01-10",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def create(self, **over: str) -> None:
        fields = {
            "followup_id": "FU-2444",
            "incident_id": "1",
            "item": "Witness statements2444",
            "owner": "Nadia2444",
            "due_date": "2027-01-11",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/incident-followups", fields)

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_due_today_named_until_completed(self) -> None:
        home = self.today()
        self.assertIn("Incident follow-ups due today", home)
        self.assertIn("FU-2444", home)
        self.assertIn("Witness statements2444", home)
        self.assertIn("Nadia2444", home)
        self.assertIn("due today 2027-01-11", home)
        self.assertNotIn("FU2-2444", home)
        self.assertIn("FU3-2444", home)
        self.assertIn("1 day overdue", home)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("FU-2444", self.today())

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM incident_followups WHERE followup_id='FU-2444'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/incident-followups/{pk}",
            {
                "form": "complete",
                "done_date": "2027-01-11",
                "done_by": "Nadia2444",
                "evidence_note": "Statements filed2444",
            },
        )
        home = self.today()
        self.assertNotIn("FU-2444", home)
        self.assertIn("FU3-2444", home)
