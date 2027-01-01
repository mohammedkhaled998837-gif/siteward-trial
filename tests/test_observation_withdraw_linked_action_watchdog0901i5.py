"""Withdrawing an observation with a live linked corrective action
is refused, so the action never answers a withdrawn source.

Hand calculation (today 2027-01-11): site Alpha0901I5 opened
2026-12-01. Observation #1 observed 2027-01-06, live 1. Linked
action "Fix0901I5 guard" owner Omar0901I5 due 2027-01-20 (9 days
after today, overdue 0): actions 1, open 1. Withdrawing observation
#1 is refused naming observation #1 and the action; withdrawn stays
0, live 1, action still open, no withdrawn audit line. Control:
observation #2 observed 2027-01-07 with no linked action withdraws
standing (withdrawn 1, live 1). After the linked action is
withdrawn on its own screen, withdrawing observation #1 stands:
withdrawn 2, live 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationWithdrawLinkedActionTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0901I5",
                "street_address": "1 River Rd",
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
        conn.executemany(
            "INSERT INTO observations(id,site_id,observed_date,description,"
            "observer,location,severity) VALUES(?,?,?,?,?,?,?)",
            [
                (
                    1,
                    1,
                    "2027-01-06",
                    "OBS0901I5 guardrail gap",
                    "Mona0901I5",
                    "Deck0901I5",
                    "high",
                ),
                (
                    2,
                    1,
                    "2027-01-07",
                    "OBS0901I5B cable trip",
                    "Mona0901I5",
                    "Yard0901I5",
                    "low",
                ),
            ],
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

    def test_observation_withdraw_under_live_action_refused(self) -> None:
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Fix0901I5 guard",
                "site_id": "1",
                "owner": "Omar0901I5",
                "due_date": "2027-01-20",
                "observation_id": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT status, observation_id FROM actions"), [("open", 1)]
        )

        status, _h, body = self.c.post(
            "/observations/1/withdraw", {"reason": "Entered twice0901I5"}
        )
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Observation #1", body)
        self.assertIn("Fix0901I5 guard", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM observations WHERE id=1"), [(0,)]
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=0"), [(2,)]
        )
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='observation' "
                "AND event='withdrawn'"
            ),
            [(0,)],
        )

        # Control: no linked action, withdraw stands.
        status, _h, body = self.c.post(
            "/observations/2/withdraw", {"reason": "Entered twice0901I5"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=0"), [(1,)]
        )

        # Deal with the live action first, then withdraw stands.
        status, _h, body = self.c.post(
            "/actions/1/withdraw", {"reason": "Duplicate work0901I5"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(
            "/observations/1/withdraw", {"reason": "Entered twice0901I5"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=1"), [(2,)]
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=0"), [(0,)]
        )


if __name__ == "__main__":
    unittest.main()
