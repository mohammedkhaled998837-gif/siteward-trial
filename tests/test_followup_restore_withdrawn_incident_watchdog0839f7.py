"""Follow-up restored under a withdrawn incident is refused.

Hand calculation first (today 2027-01-11): site Alpha0839F7
opened 2026-12-01, incident 2027-01-06 case C-0839F7.
FU-0839F7 "Replace guard0839f7", owner Omar0839F7, due
2027-01-20, open: live 1, open 1. Withdraw the follow-up
("entered twice0839f7", Mona0839F7, 2027-01-10): live 0.
Withdraw the incident ("duplicate case0839f7"): incident
withdrawn, live follow-ups 0. Restoring FU-0839F7 now is
refused naming the withdrawn incident; it stays withdrawn,
live 0. Restore the incident, then the follow-up: live 1,
open 1, once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupRestoreWithdrawnIncidentTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0839F7",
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
        self.assertTrue(status.startswith("303"), (status, body))
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            ("Worker0839F7", 1, "2027-01-06", "Guard missing0839f7", "C-0839F7"),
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

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM incident_followups WHERE withdrawn=0")[0][0]
        )

    def act(self, form: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/incident-followups/1",
            {
                "form": form,
                "reason": "entered twice0839f7",
                "actor": "Mona0839F7",
                "event_date": "2027-01-10",
            },
        )
        return status, str(body)

    def test_restore_under_withdrawn_incident_refused(self) -> None:
        status, _h, body = self.c.post(
            "/incident-followups",
            {
                "followup_id": "FU-0839F7",
                "incident_id": "1",
                "item": "Replace guard0839f7",
                "owner": "Omar0839F7",
                "due_date": "2027-01-20",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 1)

        status, body = self.act("withdraw")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 0)

        status, _h, body = self.c.post(
            "/incidents/1/withdraw", {"reason": "duplicate case0839f7"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(1,)])

        status, body = self.act("restore")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("withdrawn", body)
        self.assertIn("FU-0839F7", body)
        self.assertEqual(self.live(), 0)
        self.assertEqual(self.sql("SELECT withdrawn FROM incident_followups"), [(1,)])

        status, _h, body = self.c.post("/incidents/1/restore", {})
        self.assertTrue(status.startswith("303"), (status, body))
        status, body = self.act("restore")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 1)
        self.assertEqual(self.sql("SELECT status FROM incident_followups"), [("open",)])


if __name__ == "__main__":
    unittest.main()
