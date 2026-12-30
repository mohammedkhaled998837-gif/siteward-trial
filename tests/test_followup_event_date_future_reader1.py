"""Follow-up withdraw/restore dated tomorrow is refused (real day).

Hand expectation, today pinned 2027-01-11, incident 2027-01-06:
withdrawing the open follow-up dated 2027-01-12 (tomorrow, the
one-day typo) cannot have happened, so it is refused naming the
date and withdrawn stays exactly 0. Withdrawing dated today
2027-01-11 records, withdrawn exactly 1. Restoring dated
2027-01-12 is likewise refused and it stays withdrawn;
restoring dated today records, withdrawn back to exactly 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupEventDateFutureReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Followup Event Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker", 1, "2027-01-06", "Fell from ladder", "C-1"),
        )
        conn.commit()
        conn.close()
        status, _h, body = self.c.post(
            "/incident-followups",
            {
                "followup_id": "FU-1",
                "incident_id": "1",
                "item": "Witness statements",
                "owner": "Owner",
                "due_date": "2027-01-20",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def act(self, form: str, event_date: str) -> str:
        _status, _h, body = self.c.post(
            "/incident-followups/1",
            {
                "form": form,
                "reason": "Duplicate entry",
                "actor": "Dina",
                "event_date": event_date,
            },
        )
        return str(body)

    def test_future_event_date_refused(self) -> None:
        body = self.act("withdraw", "2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM incident_followups"), [(0,)])

        self.act("withdraw", "2027-01-11")
        self.assertEqual(self.sql("SELECT withdrawn FROM incident_followups"), [(1,)])

        body = self.act("restore", "2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM incident_followups"), [(1,)])

        self.act("restore", "2027-01-11")
        self.assertEqual(self.sql("SELECT withdrawn FROM incident_followups"), [(0,)])


if __name__ == "__main__":
    unittest.main()
