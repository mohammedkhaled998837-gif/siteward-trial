"""Safety walk restored reviving a finding closed after site closed.

Hand numbers first (today 2027-01-11): Alpha1540S18 opened
2026-12-01; walk SW-A1540S18 on 2027-01-05, finding F-A1540S18
due 2027-01-10, closed 2027-01-09. Withdraw the walk, then close
Alpha1540S18 on 2027-01-08: that stands, because site closure
checks a finding closure only under a live walk. Restoring the
walk is refused naming F-A1540S18, its closure 2027-01-09 and
Alpha1540S18 closed 2027-01-08; the walk stays withdrawn and
live walks at Alpha1540S18 stay 0, because closing that finding
on 2027-01-09 at a site closed 2027-01-08 is refused at the
close door. Control: Beta1540S18, walk 2027-01-05, finding
closed 2027-01-07, withdrawn, site closed 2027-01-08; restore
stands and live walks at Beta1540S18 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkRestoreFindingClosureSiteLife1540s18Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1540S18", "Beta1540S18"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def walk_with_closed_finding(self, tag: str, site_id: str, closed_date: str) -> int:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": f"SW-{tag}1540S18",
                "site_id": site_id,
                "walk_date": "2027-01-05",
                "walked_by": "Mona1540S18",
                "area": "Levels1540S18",
                "notes": "",
            },
        )
        walk_pk = int(
            self.sql(f"SELECT id FROM safety_walks WHERE walk_id='SW-{tag}1540S18'")[0][
                0
            ]
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": f"F-{tag}1540S18",
                "location": "Stairwell1540S18",
                "description": "Guardrail gap1540S18",
                "priority": "fix this week1540S18",
                "owner": "Foreman1540S18",
                "action_agreed": "Refit rail1540S18",
                "due_date": "2027-01-10",
            },
        )
        finding_pk = int(
            self.sql(
                f"SELECT id FROM safety_findings WHERE finding_id='F-{tag}1540S18'"
            )[0][0]
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{finding_pk}",
            {
                "form": "close",
                "closed_by": "Omar1540S18",
                "closed_date": closed_date,
                "evidence": "photo1540s18",
            },
        )
        self.post_ok(
            f"/safety-walk/{walk_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice1540s18",
                "actor": "Dana1540S18",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1540s18"},
        )
        return walk_pk

    def restore(self, walk_pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/safety-walk/{walk_pk}",
            {
                "form": "restore",
                "reason": "roster confirmed1540s18",
                "actor": "Dana1540S18",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_restore_reviving_closure_after_site_closed_refused(self) -> None:
        walk_pk = self.walk_with_closed_finding("A", "1", "2027-01-09")
        status, body = self.restore(walk_pk)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("F-A1540S18", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("Alpha1540S18", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM safety_walks WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )

        walk_pk = self.walk_with_closed_finding("B", "2", "2027-01-07")
        status, body = self.restore(walk_pk)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM safety_walks WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )
