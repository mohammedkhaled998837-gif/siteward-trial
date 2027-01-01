"""Identical live drill under a new id refused (wd11200).

Hand calculation first (today 2027-01-11): DR-11200 held
2027-01-05, kind fire, conducted by Mona11200, scenario kitchen
fire11200, assembly Gate B11200, evacuation 240 seconds,
expected 25, accounted 23, missing 2, cadence 90 days, next due
2027-04-05: live drills 1. Resubmitting the identical drill as
DR-11200B (evacuation typed 0240, cadence 090) must be refused
naming DR-11200 and live stays 1. A different drill the same
day, conducted by Omar11200, is accepted: live 2. After
withdrawing DR-11200, re-recording the identical drill is
accepted because a withdrawn drill does not block: live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillDuplicateWd11200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Drill Site11200",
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
            "drill_id": "DR-11200",
            "site_id": "1",
            "drill_date": "2027-01-05",
            "kind": "fire",
            "conducted_by": "Mona11200",
            "scenario": "kitchen fire11200",
            "assembly_point": "Gate B11200",
            "evacuation_seconds": "240",
            "expected_headcount": "25",
            "accounted_headcount": "23",
            "cadence_days": "90",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/drills", fields)
        return str(status), str(body)

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM emergency_drills WHERE withdrawn=0")[0][0]
        )

    def test_identical_live_drill_refused_counts_stand(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.create(
            drill_id="DR-11200B", evacuation_seconds="0240", cadence_days="090"
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("DR-11200", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(drill_id="DR-11200C", conducted_by="Omar11200")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        pk = int(
            self.sql("SELECT id FROM emergency_drills WHERE drill_id='DR-11200'")[0][0]
        )
        self.post_ok(
            f"/drills/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice11200",
                "actor": "Mona11200",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(), 1)
        status, _body = self.create(drill_id="DR-11200D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
