"""Follow-up made live on a withdrawn incident is refused.

Hand calculation first (today 2027-01-11, site Alpha0839F5
opened 2026-12-01): incident C-0839F5 dated 2027-01-06,
FU-0839F5A due 2027-01-15 open: live 1, open 1, done 0.
Withdraw the item: live 0. Withdraw the incident. Restoring
the item while the incident is withdrawn must be refused
naming the withdrawn case; live stays 0. Creating FU-0839F5B
on the withdrawn incident must be refused the same way; rows
stay 1, live 0. Restore the incident, then the item: live 1,
open 1 once. Then FU-0839F5B records: live 2, open 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupWithdrawnIncidentWatchdog0839F5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0839F5",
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
            ("Worker0839F5", 1, "2027-01-06", "Fell0839F5", "C-0839F5"),
        )
        conn.commit()
        conn.close()
        self.create()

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

    def create(self, **over: str) -> str:
        fields = {
            "followup_id": "FU-0839F5A",
            "incident_id": "1",
            "item": "Witness statements0839F5",
            "owner": "Omar0839F5",
            "due_date": "2027-01-15",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        _status, _h, body = self.c.post("/incident-followups", fields)
        return str(body)

    def act(self, form: str) -> str:
        _status, _h, body = self.c.post(
            "/incident-followups/1",
            {
                "form": form,
                "reason": "sheet checked0839F5",
                "actor": "Mona0839F5",
                "event_date": "2027-01-11",
            },
        )
        return str(body)

    def counts(self) -> tuple[Any, ...]:
        return self.sql("SELECT COUNT(*), SUM(withdrawn=0) FROM incident_followups")[0]

    def test_followup_live_on_withdrawn_incident_refused(self) -> None:
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 1", "open: 1", "done: 0"):
            self.assertIn(text, body)
        self.act("withdraw")
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok("/incidents/1/withdraw", {"reason": "entered twice0839F5"})

        body = self.act("restore")
        self.assertIn("withdrawn incident", body)
        self.assertEqual(self.counts(), (1, 0))

        body = self.create(
            followup_id="FU-0839F5B",
            item="Root cause0839F5",
            due_date="2027-01-20",
        )
        self.assertIn("C-0839F5", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.counts(), (1, 0))

        self.post_ok("/incidents/1/restore", {})
        self.act("restore")
        self.assertEqual(self.counts(), (1, 1))
        self.create(
            followup_id="FU-0839F5B",
            item="Root cause0839F5",
            due_date="2027-01-20",
        )
        self.assertEqual(self.counts(), (2, 2))
        body = self.get_ok("/incident-followups")
        for text in ("Live follow-ups: 2", "open: 2"):
            self.assertIn(text, body)


if __name__ == "__main__":
    unittest.main()
