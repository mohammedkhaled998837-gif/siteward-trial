"""Withdraw/restore/correct event dated after today is refused.

Hand expectation first (today 2027-01-11, month closing): a
drill held 2027-01-11 withdrawn with event_date 2027-01-12 --
tomorrow, the usual one-day typo -- has not been withdrawn yet,
so it must be refused naming event_date and today, and the drill
stays live (withdrawn 0). The same withdrawal dated today,
2027-01-11, is accepted (withdrawn 1), and restoring it dated
tomorrow is refused the same way, leaving it withdrawn.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WithdrawEventDateFutureReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Withdraw Site Reader1",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/drills",
            {
                "drill_id": "DRILL-WD-1",
                "site_id": "1",
                "kind": "fire",
                "drill_date": "2027-01-11",
                "conducted_by": "Dana Safety",
                "scenario": "Warehouse fire",
                "assembly_point": "North gate",
                "evacuation_seconds": "180",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def withdrawn(self) -> Any:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT withdrawn FROM emergency_drills WHERE drill_id='DRILL-WD-1'"
        ).fetchone()
        conn.close()
        return row[0]

    def test_tomorrow_withdraw_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Dana Safety",
                "event_date": "2027-01-12",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("event_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.withdrawn(), 0)

        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Dana Safety",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.withdrawn(), 1)

        status, _h, body = self.c.post(
            "/drills/1",
            {
                "form": "restore",
                "reason": "not a duplicate after all",
                "actor": "Dana Safety",
                "event_date": "2027-01-12",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.withdrawn(), 1)


if __name__ == "__main__":
    unittest.main()
