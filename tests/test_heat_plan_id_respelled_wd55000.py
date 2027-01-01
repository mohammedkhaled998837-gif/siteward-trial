"""Respelled heat-plan check ID refused naming the standing check.

Hand calculation first (today 2027-07-12): "HP 55000" on
2027-07-11 day shift, all ready: live 1. The same ID respelled
"hp  55000" on the night shift must be refused naming
"HP 55000", live stays 1. A different ID "HP 55001" stands:
live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanIdRespelledWd55000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 7, 12)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Heat Plan Site55000",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def check(self, check_id: str, shift: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/heat-plan",
            {
                "check_id": check_id,
                "site_id": "1",
                "check_date": "2027-07-11",
                "shift": shift,
                "checked_by": "Dina55000",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
            },
        )
        return status, str(body)

    def test_respelled_check_id_refused(self) -> None:
        status, _body = self.check("HP 55000", "day55000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT check_id FROM heat_plan_checks"), [("HP 55000",)]
        )

        _status, body = self.check("hp  55000", "night55000")
        self.assertIn("HP 55000", body)
        self.assertIn("already recorded", body)
        self.assertEqual(
            self.sql("SELECT check_id FROM heat_plan_checks"), [("HP 55000",)]
        )

        status, _body = self.check("HP 55001", "night55000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT check_id FROM heat_plan_checks ORDER BY id"),
            [("HP 55000",), ("HP 55001",)],
        )
        status, _h, body = self.c.request("GET", "/heat-plan")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live heat-plan checks: 2", str(body))


if __name__ == "__main__":
    unittest.main()
