"""Withdrawn walk finding restored due before the corrected walk.

Hand calculation first (today 2027-01-11): walk SW-1050S18 dated
2027-01-06, finding F-1050S18 due 2027-01-08: live 1, open 1.
Withdraw the finding (live 0), correct the walk date to
2027-01-09 (stands, no live finding strands), then restoring the
finding must be refused naming F-1050S18, due 2027-01-08 and walk
date 2027-01-09; it stays withdrawn, live 0, open 0. Control:
correct the walk back to 2027-01-06 and the restore stands:
live 1, open 1, 3 days overdue at 2027-01-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkFindingRestoreBeforeWalkWatchdog1050s18Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S18",
                "street_address": "1 Walk Way",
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
        self.assertNotIn("Nothing was saved", body, (path, body[-400:]))
        return str(body)

    def event(self, form: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/safety-walk/1/finding/1",
            {
                "form": form,
                "reason": "checked1050S18",
                "actor": "Dana1050S18",
                "event_date": "2027-01-10",
            },
        )
        return status, str(body)

    def correct_walk(self, walk_date: str) -> None:
        self.post_ok(
            "/safety-walk/1",
            {
                "form": "correct",
                "walk_date": walk_date,
                "walked_by": "Manager1050S18",
                "area": "Levels 1-2",
                "notes": "",
                "reason": "real walk day1050S18",
                "actor": "Dana1050S18",
                "event_date": "2027-01-10",
            },
        )

    def test_restore_due_before_walk_refused(self) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-1050S18",
                "site_id": "1",
                "walk_date": "2027-01-06",
                "walked_by": "Manager1050S18",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        self.post_ok(
            "/safety-walk/1",
            {
                "form": "add_finding",
                "finding_id": "F-1050S18",
                "location": "Stairwell1050S18",
                "description": "Guardrail gap1050S18",
                "priority": "fix this week1050S18",
                "owner": "Foreman1050S18",
                "action_agreed": "Refit rail1050S18",
                "due_date": "2027-01-08",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT withdrawn, COUNT(*) FROM safety_findings GROUP BY withdrawn"
            ),
            [(0, 1)],
        )

        status, _ = self.event("withdraw")
        self.assertTrue(status.startswith("303"), status)
        self.correct_walk("2027-01-09")
        self.assertEqual(
            self.sql("SELECT walk_date FROM safety_walks"), [("2027-01-09",)]
        )

        status, body = self.event("restore")
        self.assertIn("F-1050S18", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("before the walk", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM safety_findings WHERE id=1"), [(1,)]
        )
        status, _h, page = self.c.request("GET", "/safety-walk")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("open findings: 0", page)

        # Control: walk date back before the due date, restore stands.
        self.correct_walk("2027-01-06")
        status, _ = self.event("restore")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM safety_findings WHERE id=1"), [(0,)]
        )
        status, _h, page = self.c.request("GET", "/safety-walk/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("1 open / 1 findings", page)
        self.assertIn("3 days overdue", page)


if __name__ == "__main__":
    unittest.main()
