"""Committee withdraw/restore dated after today is refused.

Hand calculation first (today 2027-01-11): meeting MTG-0900I3
held 2027-01-06 with a 30-day cadence is next due
2027-01-06 + 30 days = 2027-02-05; live 1, withdrawn 0.
Withdrawing it with event_date 2027-01-12 (tomorrow, the usual
one-day typo) must be refused naming 2027-01-12 and today
2027-01-11, withdrawn stays 0. Withdrawing dated today stands
(withdrawn 1). Restoring dated 2027-01-12 must likewise be
refused, withdrawn stays 1; restoring dated today stands
(withdrawn 0, live 1 again).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeWithdrawFutureWatchdog0900I3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0900I3",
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
        status, _h, body = self.c.post(
            "/committee",
            {
                "meeting_id": "MTG-0900I3",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dana0900I3",
                "cadence_days": "30",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def withdrawn(self) -> int:
        return int(self.sql("SELECT withdrawn FROM committee_meetings")[0][0])

    def test_future_withdraw_and_restore_refused_today_stands(self) -> None:
        self.assertEqual(self.withdrawn(), 0)
        status, _h, body = self.c.post(
            "/committee/1",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Dana0900I3",
                "event_date": "2027-01-12",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.withdrawn(), 0)

        status, _h, body = self.c.post(
            "/committee/1",
            {
                "form": "withdraw",
                "reason": "entered twice",
                "actor": "Dana0900I3",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.withdrawn(), 1)

        status, _h, body = self.c.post(
            "/committee/1",
            {
                "form": "restore",
                "reason": "it was held",
                "actor": "Dana0900I3",
                "event_date": "2027-01-12",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.withdrawn(), 1)

        status, _h, body = self.c.post(
            "/committee/1",
            {
                "form": "restore",
                "reason": "it was held",
                "actor": "Dana0900I3",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.withdrawn(), 0)


if __name__ == "__main__":
    unittest.main()
