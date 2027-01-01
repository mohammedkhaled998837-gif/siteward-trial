"""Respelled live incident follow-up item resubmitted is refused.

Hand calculation first (today 2027-01-11): incident 2027-01-06,
FU-25000A "Replace guard25000", owner Omar25000, due 2027-01-20,
open: live 1, open 1. The same item sent again under FU-25000B
typed "replace  guard25000" (case and spacing variant) must be
refused naming FU-25000A, live staying 1: one item is not two.
A different item "Retrain crew25000" is a real second follow-up:
live 2. Withdraw FU-25000A ("entered twice25000"): live 1.
Re-recording "Replace guard25000" then stands, because a
withdrawn item does not block: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FollowupItemRespelledWd25000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Followup Site25000",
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
            ("Worker25000", 1, "2027-01-06", "Guard missing25000", "C-25000"),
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

    def create(self, **over: str) -> tuple[str, Any, str]:
        fields = {
            "followup_id": "FU-25000A",
            "incident_id": "1",
            "item": "Replace guard25000",
            "owner": "Omar25000",
            "due_date": "2027-01-20",
            "status": "open",
            "done_date": "",
            "done_by": "",
            "evidence_note": "",
            "notes": "",
        }
        fields.update(over)
        status, headers, body = self.c.post("/incident-followups", fields)
        return status, headers, str(body)

    def test_respelled_live_item_refused_counts_stand(self) -> None:
        status, _h, body = self.create()
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 1)

        status, _h, body = self.create(
            followup_id="FU-25000B", item="replace  guard25000"
        )
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("FU-25000A", body)
        self.assertEqual(self.live(), 1)

        status, _h, body = self.create(
            followup_id="FU-25000C", item="Retrain crew25000"
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 2)

        status, _h, body = self.c.post(
            "/incident-followups/1",
            {
                "form": "withdraw",
                "reason": "entered twice25000",
                "actor": "Mona25000",
                "event_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body))
        self.assertEqual(self.live(), 1)

        status, _h, body = self.create(followup_id="FU-25000D")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM incident_followups WHERE withdrawn=1"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
