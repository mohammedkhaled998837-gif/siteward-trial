"""Overdue incident follow-ups stay named on Today with owner.

Hand first, today 2027-01-11, incident C-2381 on 2027-01-05:
- FU-2381 witness statements, owner Nadia2381, due 2027-01-08
  open -> 3 days overdue.
- FU2-2381 root-cause review, owner Omar2381, due 2027-01-10
  open -> 1 day overdue.
- FU3-2381 insurer notified, due 2027-01-20 open -> not overdue,
  absent from the card.
Reopening the app keeps both named; completing FU-2381 with
evidence clears only that follow-up.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentFollowupMorningWd2381Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site2381",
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
            ("Worker2381", 1, "2027-01-05", "Fell from ladder2381", "C-2381"),
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> None:
        fields = {
            "followup_id": "FU-2381",
            "incident_id": "1",
            "item": "Witness statements2381",
            "owner": "Nadia2381",
            "due_date": "2027-01-08",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/incident-followups", fields)

    def card(self, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find("Incident follow-ups overdue")
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def test_overdue_named_until_completed(self) -> None:
        self.create()
        self.create(
            followup_id="FU2-2381",
            item="Root cause review2381",
            owner="Omar2381",
            due_date="2027-01-10",
        )
        self.create(
            followup_id="FU3-2381",
            item="Insurer notified2381",
            owner="Nadia2381",
            due_date="2027-01-20",
        )

        card = self.card()
        self.assertIn("FU-2381", card)
        self.assertIn("Witness statements2381", card)
        self.assertIn("Nadia2381", card)
        self.assertIn("C-2381", card)
        self.assertIn("2027-01-08", card)
        self.assertIn("3 days overdue", card)
        self.assertIn("FU2-2381", card)
        self.assertIn("Omar2381", card)
        self.assertIn("1 day overdue", card)
        self.assertNotIn("FU3-2381", card)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("FU-2381", self.card(reopened))

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM incident_followups WHERE followup_id='FU-2381'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/incident-followups/{pk}",
            {
                "form": "complete",
                "done_date": "2027-01-11",
                "done_by": "Nadia2381",
                "evidence_note": "Statements filed2381",
            },
        )
        card = self.card()
        self.assertNotIn("FU-2381", card)
        self.assertIn("FU2-2381", card)
        self.assertNotIn("FU3-2381", card)
