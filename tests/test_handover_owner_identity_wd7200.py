"""Handover reassign moves every open action the outgoing
manager owns, however their name was typed.

Hand calculation first (today 2027-01-11): safety manager
Dana7200 since 2027-01-01. Open actions: "Fix rail7200" owner
Dana7200, "Guard gate7200" owner dana7200 (same person, typed
lowercase), "Paint line7200" owner Omar7200; "Old sign7200"
owner dana7200 already closed. Handover to Mona7200 effective
2027-01-12 with reassign=yes moves both open Dana actions
(2 moved) and leaves Omar's open action and the closed action
as recorded.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HandoverOwnerIdentityWd7200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Handover7200 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "safety_manager_name": "Dana7200",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Yard7200",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        for title, owner in (
            ("Fix rail7200", "Dana7200"),
            ("Guard gate7200", "dana7200"),
            ("Paint line7200", "Omar7200"),
            ("Old sign7200", "dana7200"),
        ):
            self.post_ok(
                "/actions/new",
                {
                    "title": title,
                    "site_id": "1",
                    "owner": owner,
                    "due_date": "2027-01-20",
                },
            )
        closed_id = self.sql("SELECT id FROM actions WHERE title='Old sign7200'")[0][0]
        self.post_ok(
            f"/actions/{closed_id}",
            {
                "form": "close",
                "evidence_note": "Sign replaced7200",
                "verified_by": "Vera7200",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def test_reassign_moves_case_variant_owner_actions(self) -> None:
        self.post_ok(
            "/settings",
            {
                "form": "handover",
                "new_manager_name": "Mona7200",
                "effective_date": "2027-01-12",
                "reason": "Rotation7200",
                "reassign_open_actions": "yes",
            },
        )
        self.assertEqual(
            self.sql("SELECT title, owner, status FROM actions ORDER BY id"),
            [
                ("Fix rail7200", "Mona7200", "open"),
                ("Guard gate7200", "Mona7200", "open"),
                ("Paint line7200", "Omar7200", "open"),
                ("Old sign7200", "dana7200", "closed"),
            ],
        )
        audit = self.sql("SELECT detail FROM audit_log WHERE event='handover'")
        self.assertEqual(len(audit), 1)
        self.assertIn("open actions reassigned: 2", str(audit[0][0]))


if __name__ == "__main__":
    unittest.main()
