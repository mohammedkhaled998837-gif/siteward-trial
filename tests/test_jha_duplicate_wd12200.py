"""Identical live JHA under a new id refused (wd12200).

Hand calculation first (today 2027-01-11): JHA-12200 "Deck
pour12200" at Level 312200, prepared by Mona12200 on
2027-01-04, review due 2027-04-10: live 1, draft 1.
Resubmitting the identical analysis as JHA-12200B (task typed
with different spacing and case) must be refused naming
JHA-12200 and live stays 1. A different analysis the same day,
prepared by Omar12200, is accepted: live 2. After withdrawing
JHA-12200, re-recording the identical analysis is accepted
because a withdrawn analysis does not block: live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaDuplicateWd12200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "JHA Site12200",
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
            "jha_id": "JHA-12200",
            "site_id": "1",
            "task": "Deck pour12200",
            "location": "Level 312200",
            "prepared_by": "Mona12200",
            "prepared_date": "2027-01-04",
            "review_due_date": "2027-04-10",
        }
        fields.update(over)
        status, _h, body = self.c.post("/jha", fields)
        return str(status), str(body)

    def live(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM job_hazard_analyses WHERE status != 'withdrawn'"
            )[0][0]
        )

    def test_identical_live_jha_refused_counts_stand(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.create(jha_id="JHA-12200B", task="deck  pour12200")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("JHA-12200", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(jha_id="JHA-12200C", prepared_by="Omar12200")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        pk = int(
            self.sql("SELECT id FROM job_hazard_analyses WHERE jha_id='JHA-12200'")[0][
                0
            ]
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice12200",
                "actor": "Mona12200",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(), 1)
        status, _body = self.create(jha_id="JHA-12200D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
