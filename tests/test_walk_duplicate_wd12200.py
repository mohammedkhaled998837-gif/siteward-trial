"""Identical live safety walk under a new id refused (wd12200).

Hand calculation first (today 2027-01-11): SW-12200 on 2027-01-08,
walked by Mona12200, area Levels 1-2, notes weekly12200: live walks
1. Resubmitting the identical walk as SW-12200B (walked_by respelled
with different case and spacing) must be refused naming SW-12200 and
live stays 1. A different walk the same day, walked by Omar12200, is
accepted: live 2. After withdrawing SW-12200, re-recording the
identical walk is accepted because a withdrawn walk does not block:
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


class WalkDuplicateWd12200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site12200",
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

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=0")[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "walk_id": "SW-12200",
            "site_id": "1",
            "walk_date": "2027-01-08",
            "walked_by": "Mona12200",
            "area": "Levels 1-2",
            "notes": "weekly12200",
        }
        fields.update(over)
        status, _h, body = self.c.post("/safety-walk", fields)
        return str(status), str(body)

    def test_identical_live_walk_refused_counts_stand(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.create(walk_id="SW-12200B", walked_by=" mona12200 ")
        self.assertIn("SW-12200", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(walk_id="SW-12200C", walked_by="Omar12200")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        walk_pk = self.sql("SELECT id FROM safety_walks WHERE walk_id='SW-12200'")[0][0]
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice12200",
                "actor": "Mona12200",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(), 1)

        status, _body = self.create(walk_id="SW-12200D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
