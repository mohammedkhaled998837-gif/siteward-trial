"""Reopening a closed action after its site closed refused.

Hand numbers first: today 2027-01-07, Alpha1540S29/Beta1540S29/
Gamma1540S29 opened 2026-12-01, one action each due 2027-01-20,
each closed 2027-01-07 (closed 3). Today 2027-01-11: Alpha closed
2027-01-08 stands (a closed action is not faced at closure), but
reopening its action is refused naming Alpha1540S29 and 2027-01-08;
it stays closed with evidence standing and reopened history 0,
because closing an action is dated today only, so an action reopened
after closure could never be closed again. Beta closed 2027-01-11
(closure day is today): reopen stands open and closing again the
same day stands closed. Gamma still open: reopen stands open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionReopenSiteClosedWatchdog1540s29Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = [date(2027, 1, 7)]
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today[0]))
        for name in ("Alpha1540S29", "Beta1540S29", "Gamma1540S29"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def closed_action(self, site_id: int, title: str) -> int:
        self.post_ok(
            "/actions/new",
            {
                "title": title,
                "description": "",
                "site_id": str(site_id),
                "owner": "Owner1540S29",
                "due_date": "2027-01-20",
            },
        )
        aid = int(self.sql("SELECT MAX(id) FROM actions")[0][0])
        self.post_ok(
            f"/actions/{aid}",
            {
                "form": "close",
                "evidence_note": "guard fitted1540s29",
                "verified_by": "Verifier1540S29",
            },
        )
        return aid

    def test_reopen_after_site_closed_refused(self) -> None:
        alpha = self.closed_action(1, "Guard1540S29")
        beta = self.closed_action(2, "Rail1540S29")
        gamma = self.closed_action(3, "Sign1540S29")
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='closed'"), [(3,)]
        )
        self.today[0] = date(2027, 1, 11)
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "finished1540s29"},
        )
        status, _h, body = self.c.post(
            f"/actions/{alpha}",
            {"form": "reopen", "reason": "fix rejected1540s29"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1540S29", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT status, closed_date, verified_by, evidence_note "
                f"FROM actions WHERE id={alpha}"
            ),
            [("closed", "2027-01-07", "Verifier1540S29", "guard fitted1540s29")],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM action_history "
                f"WHERE action_id={alpha} AND event='reopened'"
            ),
            [(0,)],
        )

        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-11", "closure_reason": "finished1540s29"},
        )
        self.post_ok(
            f"/actions/{beta}", {"form": "reopen", "reason": "fix rejected1540s29"}
        )
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={beta}"), [("open",)]
        )
        self.post_ok(
            f"/actions/{beta}",
            {
                "form": "close",
                "evidence_note": "refitted1540s29",
                "verified_by": "Verifier1540S29",
            },
        )
        self.assertEqual(
            self.sql(f"SELECT status, closed_date FROM actions WHERE id={beta}"),
            [("closed", "2027-01-11")],
        )

        self.post_ok(
            f"/actions/{gamma}", {"form": "reopen", "reason": "fix rejected1540s29"}
        )
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={gamma}"), [("open",)]
        )


if __name__ == "__main__":
    unittest.main()
