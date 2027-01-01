"""Safety-walk finding reopened after its site closed: refused.

Hand calculation first (today 2027-01-11): Alpha1646S5 opened
2026-12-01; walk SW-1646S5 2027-01-07; finding F-1646S5 due
2027-01-09 -> live 1, open 1, closed 0. Close it 2027-01-07 ->
open 0, closed 1. Close the site 2027-01-08 stands. Reopen event
2027-01-09 must be refused naming Alpha1646S5 and 2027-01-08;
counts stay open 0, closed 1. Reopen event 2027-01-08 (the closure
day itself) stands -> open 1, closed 0; close again 2027-01-08
stands -> open 0, closed 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FindingReopenSiteLifeMain1646Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1646S5",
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
                "walk_id": "SW-1646S5",
                "site_id": "1",
                "walk_date": "2027-01-07",
                "walked_by": "Mona1646S5",
                "area": "Deck1646S5",
                "notes": "",
            },
        )
        self.walk_pk = int(self.sql("SELECT id FROM safety_walks")[0][0])
        self.post_ok(
            f"/safety-walk/{self.walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-1646S5",
                "location": "Stairwell1646S5",
                "description": "Gap F-1646S5",
                "priority": "fix this week1646S5",
                "owner": "Foreman1646S5",
                "action_agreed": "Refit1646S5",
                "due_date": "2027-01-09",
            },
        )
        self.finding_pk = int(self.sql("SELECT id FROM safety_findings")[0][0])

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

    def post_refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body, (path, status, body[-600:]))

    def counts(self) -> tuple[int, int]:
        closed = int(
            self.sql(
                "SELECT COUNT(*) FROM safety_findings "
                "WHERE withdrawn=0 AND closed_date<>''"
            )[0][0]
        )
        live = int(
            self.sql("SELECT COUNT(*) FROM safety_findings WHERE withdrawn=0")[0][0]
        )
        return live - closed, closed

    def finding_path(self) -> str:
        return f"/safety-walk/{self.walk_pk}/finding/{self.finding_pk}"

    def test_reopen_after_site_closed_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok(
            self.finding_path(),
            {
                "form": "close",
                "closed_by": "Mona1646S5",
                "closed_date": "2027-01-07",
                "evidence": "Rail refitted1646S5",
            },
        )
        self.assertEqual(self.counts(), (0, 1))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1646S5"},
        )

        self.post_refused(
            self.finding_path(),
            {
                "form": "reopen",
                "reason": "rail loose again1646S5",
                "actor": "Mona1646S5",
                "event_date": "2027-01-09",
            },
            "Alpha1646S5",
            "2027-01-08",
        )
        self.assertEqual(self.counts(), (0, 1))
        self.assertEqual(
            self.sql("SELECT closed_date FROM safety_findings")[0][0], "2027-01-07"
        )

        # The closure day itself stands, and it can close again then.
        self.post_ok(
            self.finding_path(),
            {
                "form": "reopen",
                "reason": "rail loose again1646S5",
                "actor": "Mona1646S5",
                "event_date": "2027-01-08",
            },
        )
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok(
            self.finding_path(),
            {
                "form": "close",
                "closed_by": "Mona1646S5",
                "closed_date": "2027-01-08",
                "evidence": "Rail refitted again1646S5",
            },
        )
        self.assertEqual(self.counts(), (0, 1))


if __name__ == "__main__":
    unittest.main()
