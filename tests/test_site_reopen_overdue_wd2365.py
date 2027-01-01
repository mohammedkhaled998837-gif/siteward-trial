"""Site closed then reopened: overdue work and issued month stay.

Hand expectation, written before running. Today 2027-01-11.
- December 2026 month issued 2027-01-05; its issued copy must
  read byte-identical after closure and reopening.
- Hazard HZ-2365 reported 2027-01-05, converted to action
  "Refit guard2365" due 2027-01-08: 3 days overdue on Today.
- Closing Alpha Yard 2027-01-10 transfers the open action to a
  named owner (it cannot be silently dropped); reopening
  2027-01-11 with a reason keeps it named on Today, still
  3 days overdue. Closing the action clears only it.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteReopenOverdueWd2365Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 5)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/settings",
            {
                "safety_manager_name": "Mona2365",
                "safety_manager_since": "2026-11-02",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2365",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-11-02",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def issued(self) -> str:
        # The page carries a fresh form token each render; the
        # frozen figures are everything else, byte for byte.
        return re.sub(
            r'value="[0-9a-f]{32}"', 'value="TOKEN"', self.get_ok("/reports/issued/1")
        )

    def test_reopen_keeps_overdue_action_and_issued_month(self) -> None:
        self.post_ok(
            "/reports/issue",
            {"start": "2026-12-01", "end": "2026-12-31", "reason": ""},
        )
        issued_before = self.issued()

        self.post_ok(
            "/hazards",
            {
                "report_id": "HZ-2365",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-05",
                "reporter": "Sara2365",
                "location": "Bay 3",
                "description": "Guard missing2365",
                "immediate_action": "Area taped off",
            },
        )
        hid = int(self.sql("SELECT id FROM hazard_reports")[0][0])
        self.post_ok(
            f"/hazards/{hid}/convert",
            {
                "title": "Refit guard2365",
                "owner": "Nadia2365",
                "due_date": "2027-01-08",
            },
        )
        action_id = int(self.sql("SELECT action_id FROM hazard_reports")[0][0])

        self.today = date(2027, 1, 11)
        body = self.get_ok("/")
        self.assertIn("Refit guard2365", body)
        self.assertIn("3 days overdue", body)

        # Closure without naming the open action's fate is refused.
        _s, _h, refused = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-10", "closure_reason": "Work paused2365"},
        )
        self.assertIn("Refit guard2365", str(refused))
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])

        self.post_ok(
            "/sites/1/close",
            {
                "closed_date": "2027-01-10",
                "closure_reason": "Work paused2365",
                f"action_owner_{action_id}": "Omar2365",
            },
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-10",)])
        self.assertEqual(
            self.sql("SELECT owner, status FROM actions"),
            [("Omar2365", "open")],
        )

        self.post_ok("/sites/1/reopen", {"reason": "Work resumed2365"})
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])

        body = self.get_ok("/")
        self.assertIn("Refit guard2365", body)
        self.assertIn("Omar2365", body)
        self.assertIn("Hazard HZ-2365", body)
        self.assertIn("3 days overdue", body)
        self.assertEqual(self.issued(), issued_before)

        self.post_ok(
            f"/actions/{action_id}",
            {
                "form": "close",
                "evidence_note": "Guard refitted2365",
                "verified_by": "Sara2365",
            },
        )
        self.assertNotIn("Refit guard2365", self.get_ok("/"))
        self.assertEqual(self.issued(), issued_before)


if __name__ == "__main__":
    unittest.main()
