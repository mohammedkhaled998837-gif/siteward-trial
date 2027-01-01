"""Restoring or correcting into an identical live drill refused.

Hand calculation first (today 2027-01-11): DR-30000 held
2027-01-05, fire, Mona30000, kitchen fire30000, Gate B30000,
evacuation 240 seconds, expected 25, accounted 23, missing 2,
cadence 90 days, next due 2027-04-05: live 1. Withdraw it and
re-record the identical drill as DR-30000D: live 1, withdrawn 1.
Restoring DR-30000 must be refused naming DR-30000D, live stays 1.
DR-30000C identical except evacuation 241: live 2. Correcting its
evacuation to 240 makes it identical to DR-30000D: refused naming
DR-30000D, evacuation stays 241. Correcting to 242 is accepted.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillRestoreDuplicateWd30000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Drill Site30000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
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

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "drill_id": "DR-30000",
            "site_id": "1",
            "drill_date": "2027-01-05",
            "kind": "fire",
            "conducted_by": "Mona30000",
            "scenario": "kitchen fire30000",
            "assembly_point": "Gate B30000",
            "evacuation_seconds": "240",
            "expected_headcount": "25",
            "accounted_headcount": "23",
            "cadence_days": "90",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/drills", fields)
        return str(status), str(body)

    def pk(self, drill_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM emergency_drills WHERE drill_id='{drill_id}'")[0][
                0
            ]
        )

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM emergency_drills WHERE withdrawn=0")[0][0]
        )

    def test_restore_and_correction_into_identical_live_refused(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        self.post_ok(
            f"/drills/{self.pk('DR-30000')}",
            {
                "form": "withdraw",
                "reason": "entered twice30000",
                "actor": "Mona30000",
                "event_date": "2027-01-10",
            },
        )
        status, _body = self.create(drill_id="DR-30000D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, _h, body = self.c.post(
            f"/drills/{self.pk('DR-30000')}",
            {
                "form": "restore",
                "reason": "sheet confirmed30000",
                "actor": "Omar30000",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(str(status).startswith("303"), (status, str(body)[-400:]))
        self.assertIn("DR-30000D", str(body))
        self.assertEqual(self.live(), 1)

        status, _body = self.create(drill_id="DR-30000C", evacuation_seconds="241")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        correct = {
            "form": "correct",
            "evacuation_seconds": "240",
            "expected_headcount": "25",
            "accounted_headcount": "23",
            "reason": "stopwatch reread30000",
            "actor": "Mona30000",
            "event_date": "2027-01-11",
        }
        status, _h, body = self.c.post(f"/drills/{self.pk('DR-30000C')}", correct)
        self.assertFalse(str(status).startswith("303"), (status, str(body)[-400:]))
        self.assertIn("DR-30000D", str(body))
        self.assertEqual(
            self.sql(
                "SELECT evacuation_seconds FROM emergency_drills "
                "WHERE drill_id='DR-30000C'"
            )[0][0],
            241,
        )
        self.assertEqual(self.live(), 2)

        correct["evacuation_seconds"] = "242"
        status, _h, _body = self.c.post(f"/drills/{self.pk('DR-30000C')}", correct)
        self.assertTrue(str(status).startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
