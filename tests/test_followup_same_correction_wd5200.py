"""Incident follow-up correction with recorded values refused.

Hand calculation first (today 2027-01-11): incident 2027-01-06,
FU-5200A due 2027-01-09 done 2027-01-10 by Dana5200, owner
Ownerr5200; FU-5200B due 2027-01-15 open. Live 2, open 1, done 1,
overdue 0, done 50.00%. Resubmitting the correction form with
every recorded value (item, owner, due date, done by) must be
refused by name and write no history. A real owner correction
Ownerr5200 -> Owner5200 writes one history line and leaves
status, done date and counts standing; resubmitting it is
refused the same way. Blank owner and no reason refused,
nothing stored.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupSameCorrectionWd5200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Followup Site5200",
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
            ("Worker5200", 1, "2027-01-06", "Fell from ladder5200", "C-5200"),
        )
        conn.commit()
        conn.close()
        self.create(
            followup_id="FU-5200A",
            item="Witness statements5200",
            owner="Ownerr5200",
            due_date="2027-01-09",
            status="done",
            done_date="2027-01-10",
            done_by="Dana5200",
            evidence_note="Statements filed5200",
        )
        self.create(
            followup_id="FU-5200B",
            item="Root cause review5200",
            due_date="2027-01-15",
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> None:
        fields = {
            "followup_id": "FU-5200A",
            "incident_id": "1",
            "item": "Witness statements5200",
            "owner": "Owner5200",
            "due_date": "2027-01-09",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/incident-followups", fields)

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "item": "Witness statements5200",
            "owner": "Ownerr5200",
            "due_date": "2027-01-09",
            "done_by": "Dana5200",
            "reason": "checked5200",
            "actor": "Lead5200",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        _status, _h, body = self.c.post("/incident-followups/1", fields)
        return str(body)

    def note(self) -> str:
        return str(
            self.sql("SELECT correction_note FROM incident_followups WHERE id=1")[0][0]
            or ""
        )

    def test_recorded_values_correction_refused(self) -> None:
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 1", "done: 1", "50.00%"):
            self.assertIn(text, body)
        self.assertEqual(self.note(), "")

        refusal = self.correct()
        self.assertIn("already stands", refusal)
        self.assertIn("FU-5200A", refusal)
        self.assertEqual(self.note(), "")

        self.correct(owner="Owner5200", reason="owner misspelled5200")
        self.assertIn("Ownerr5200 -> Owner5200", self.note())
        page = self.get_ok("/incident-followups/1")
        self.assertIn("status <b>done</b>", page)
        self.assertIn("Done by Dana5200 on 2027-01-10", page)

        refusal = self.correct(owner="Owner5200")
        self.assertIn("already stands", refusal)
        self.assertEqual(self.note().count("Corrected"), 1)

        for over in ({"owner": ""}, {"owner": "Other5200", "reason": ""}):
            self.correct(**over)
            self.assertEqual(self.note().count("Corrected"), 1)
            rows = self.sql("SELECT owner FROM incident_followups WHERE id=1")
            self.assertEqual(rows[0][0], "Owner5200")


if __name__ == "__main__":
    unittest.main()
