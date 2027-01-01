"""Withdrawn action restored into an identical open action.

Hand calculation first (today 2027-01-11):
- Action A "Guard edge1050S5", owner Karim1050S5, due
  2027-01-20: open 1.
- Withdraw A: open 0, withdrawn 1.
- Action B identical respelled, same site and due date: stands
  (A is not open), open 1.
- Restore A with no tick: refused naming B; A stays withdrawn,
  open 1. Tick with no reason: refused the same way.
- Restore A with tick and reason: stands; open 2, withdrawn 0,
  one separate-work audit row.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionRestoreDuplicate1050s5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S5",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def counts(self) -> tuple[Any, Any]:
        open_n = self.sql("SELECT COUNT(*) FROM actions WHERE status='open'")[0][0]
        withdrawn = self.sql("SELECT COUNT(*) FROM actions WHERE status='withdrawn'")[
            0
        ][0]
        return open_n, withdrawn

    def test_restore_into_identical_open_action_needs_confirmation(self) -> None:
        self.post_ok(
            "/actions/new",
            {
                "title": "Guard edge1050S5",
                "site_id": "1",
                "owner": "Karim1050S5",
                "due_date": "2027-01-20",
            },
        )
        a_id = self.sql("SELECT id FROM actions")[0][0]
        self.assertEqual(self.counts(), (1, 0))

        self.post_ok(
            f"/actions/{a_id}/withdraw", {"reason": "Duplicate paperwork1050S5"}
        )
        self.assertEqual(self.counts(), (0, 1))

        self.post_ok(
            "/actions/new",
            {
                "title": "guard  edge1050S5",
                "site_id": "1",
                "owner": "karim1050S5",
                "due_date": "2027-01-20",
            },
        )
        b_id = self.sql("SELECT MAX(id) FROM actions")[0][0]
        self.assertNotEqual(a_id, b_id)
        self.assertEqual(self.counts(), (1, 1))

        # No tick: refused naming the standing identical action.
        _s, _h, body = self.c.post(f"/actions/{a_id}/restore", {})
        self.assertIn("identical open action already exists", body)
        self.assertIn(f"action #{b_id}", body)
        self.assertEqual(self.counts(), (1, 1))

        # Tick without a reason: still refused, nothing restored.
        _s, _h, body = self.c.post(
            f"/actions/{a_id}/restore", {"confirm_duplicate_action": "1"}
        )
        self.assertIn("reason is required", body.lower())
        self.assertEqual(self.counts(), (1, 1))

        # Tick with a reason: separate work, restored and audited.
        self.post_ok(
            f"/actions/{a_id}/restore",
            {
                "confirm_duplicate_action": "1",
                "duplicate_action_reason": "Second edge1050S5, same guard",
            },
        )
        self.assertEqual(self.counts(), (2, 0))
        details = self.sql(
            "SELECT detail FROM audit_log WHERE event='separate action confirmed'"
        )
        self.assertEqual(len(details), 1)
        self.assertIn("Second edge1050S5", details[0][0])


if __name__ == "__main__":
    unittest.main()
