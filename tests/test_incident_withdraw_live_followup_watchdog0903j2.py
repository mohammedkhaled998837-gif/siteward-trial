"""Incident withdrawn under a live follow-up is refused.

Hand calculation first (today 2027-01-11, site Alpha0903J2
opened 2026-12-01): incident C-0903J2 dated 2027-01-06,
FU-0903J2A due 2027-01-15 (4 days after today, overdue 0) open:
live 1, open 1, done 0. Withdrawing incident #1 must be refused
naming C-0903J2 and FU-0903J2A; incident withdrawn stays 0,
follow-up live 1 open 1, no withdrawn audit line. Control:
C-0903J2B dated 2027-01-07 with no follow-up withdraws (withdrawn
1). After FU-0903J2A is withdrawn on its own screen (live 0),
withdrawing incident #1 stands: withdrawn 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentWithdrawLiveFollowupWatchdog0903J2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0903J2",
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
        conn.executemany(
            "INSERT INTO incidents(employee_name, site_id, incident_date,"
            " description, case_number) VALUES(?,?,?,?,?)",
            [
                ("Worker0903J2", 1, "2027-01-06", "Fell0903J2", "C-0903J2"),
                ("Worker0903J2B", 1, "2027-01-07", "Slipped0903J2", "C-0903J2B"),
            ],
        )
        conn.commit()
        conn.close()
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": "FU-0903J2A",
                "incident_id": "1",
                "item": "Witness statements0903J2",
                "owner": "Omar0903J2",
                "due_date": "2027-01-15",
                "status": "open",
                "done_date": "",
                "done_by": "",
                "evidence_note": "",
                "notes": "",
            },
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

    def test_incident_withdraw_under_live_followup_refused(self) -> None:
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*), SUM(withdrawn=0),"
                " SUM(withdrawn=0 AND status='open') FROM incident_followups"
            )[0],
            (1, 1, 1),
        )
        body = self.post_ok("/incidents/1/withdraw", {"reason": "entered twice0903J2"})
        self.assertIn("C-0903J2", body)
        self.assertIn("FU-0903J2A", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM incidents WHERE id=1")[0], (0,)
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='incident'"
                " AND entity_id='1' AND event='withdrawn'"
            )[0],
            (0,),
        )

        # Control: a case with no follow-up withdraws.
        self.post_ok("/incidents/2/withdraw", {"reason": "entered twice0903J2"})
        self.assertEqual(self.sql("SELECT SUM(withdrawn) FROM incidents")[0], (1,))

        # Withdraw the item on its own screen, then the case stands.
        self.post_ok(
            "/incident-followups/1",
            {
                "form": "withdraw",
                "reason": "sheet checked0903J2",
                "actor": "Mona0903J2",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql("SELECT SUM(withdrawn=0) FROM incident_followups")[0], (0,)
        )
        self.post_ok("/incidents/1/withdraw", {"reason": "entered twice0903J2"})
        self.assertEqual(self.sql("SELECT SUM(withdrawn) FROM incidents")[0], (2,))
