"""A withdrawn finding restored onto its withdrawn walk: refused.

Hand calculation first (today 2027-01-11): Alpha1210S6 opened
2026-12-01; walk SW-1210S6 dated 2027-01-07; findings
F-1210S6-A due 2027-01-09 and F-1210S6-B due 2027-01-10, so
live findings 2, open 2, closed 0. Withdraw finding B: live 1,
open 1. Withdraw the walk: live walks 0. Restoring B while the
walk is withdrawn is refused naming SW-1210S6 withdrawn, and B
stays withdrawn (live findings still 1). Restoring the walk
stands (live walks 1) with live findings still 1, A only.
Restoring B on the live walk then stands: live findings 2,
open 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SafetyFindingRestoreWithdrawnWalkWatchdog1210s6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S6",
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
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-1210S6",
                "site_id": "1",
                "walk_date": "2027-01-07",
                "walked_by": "Mona1210S6",
                "area": "Deck1210S6",
                "notes": "",
            },
        )
        self.walk_pk = int(self.sql("SELECT id FROM safety_walks")[0][0])
        for finding_id, location, due in (
            ("F-1210S6-A", "Stairwell1210S6", "2027-01-09"),
            ("F-1210S6-B", "Walkway1210S6", "2027-01-10"),
        ):
            self.post_ok(
                f"/safety-walk/{self.walk_pk}",
                {
                    "form": "add_finding",
                    "finding_id": finding_id,
                    "location": location,
                    "description": f"Gap {finding_id}",
                    "priority": "fix this week1210S6",
                    "owner": "Foreman1210S6",
                    "action_agreed": "Refit1210S6",
                    "due_date": due,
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

    def counts(self) -> tuple[int, int, int]:
        live = int(
            self.sql("SELECT COUNT(*) FROM safety_findings WHERE withdrawn=0")[0][0]
        )
        closed = int(
            self.sql(
                "SELECT COUNT(*) FROM safety_findings "
                "WHERE withdrawn=0 AND closed_date<>''"
            )[0][0]
        )
        return live, live - closed, closed

    def reason_form(self, form: str, reason: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": reason,
            "actor": "Mona1210S6",
            "event_date": "2027-01-11",
        }

    def test_restore_finding_onto_withdrawn_walk_refused(self) -> None:
        self.assertEqual(self.counts(), (2, 2, 0))
        b_pk = int(
            self.sql("SELECT id FROM safety_findings WHERE finding_id='F-1210S6-B'")[0][
                0
            ]
        )
        finding_path = f"/safety-walk/{self.walk_pk}/finding/{b_pk}"

        self.post_ok(finding_path, self.reason_form("withdraw", "Duplicate1210S6"))
        self.assertEqual(self.counts(), (1, 1, 0))

        self.post_ok(
            f"/safety-walk/{self.walk_pk}",
            self.reason_form("withdraw", "Walk superseded1210S6"),
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=0"), [(0,)]
        )

        status, _h, body = self.c.post(
            finding_path, self.reason_form("restore", "Keep on walk1210S6")
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("SW-1210S6", body)
        self.assertIn("withdrawn", body)
        self.assertEqual(self.counts(), (1, 1, 0))
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM safety_findings WHERE finding_id='F-1210S6-B'"
            ),
            [(1,)],
        )

        # Restoring the walk revives only the findings that stood
        # live on it: A, not the still-withdrawn B.
        self.post_ok(
            f"/safety-walk/{self.walk_pk}",
            self.reason_form("restore", "Walk stands1210S6"),
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=0"), [(1,)]
        )
        self.assertEqual(self.counts(), (1, 1, 0))

        # Control: restoring B on the live walk stands.
        self.post_ok(finding_path, self.reason_form("restore", "Keep on walk1210S6"))
        self.assertEqual(self.counts(), (2, 2, 0))


if __name__ == "__main__":
    unittest.main()
