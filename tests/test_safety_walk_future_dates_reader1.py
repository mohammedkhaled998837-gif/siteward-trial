"""Safety-walk happened dates typed tomorrow are refused (real-day).

Hand expectation, today 2027-01-11: a walk and a finding closure
are things that happened, so walk_date or closed_date typed one
day late (2027-01-12, the usual typo) is refused naming the date
and today, and nothing is stored. A due_date is planned, so
2027-01-12 stays free. A walk dated today records normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SafetyWalkFutureDatesReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/sites",
            {
                "name": "S",
                "street_address": "1 Rd",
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

    def walk(self, walk_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/safety-walk",
            {
                "walk_id": "SW-1",
                "site_id": "1",
                "walk_date": walk_date,
                "walked_by": "Manager",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        return status, str(body)

    def test_tomorrow_walk_and_close_refused_due_free(self) -> None:
        status, body = self.walk("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM safety_walks"), [(0,)])

        status, _body = self.walk("2027-01-11")
        self.assertTrue(status.startswith("303"), status)
        walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]

        # Planned due date tomorrow stays free.
        status, _h, _b = self.c.post(
            f"/safety-walk/{walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-1",
                "location": "Stairwell",
                "description": "Guardrail gap",
                "priority": "fix this week",
                "owner": "Foreman",
                "action_agreed": "Refit rail",
                "due_date": "2027-01-12",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        finding_pk = self.sql("SELECT id FROM safety_findings")[0][0]

        status, _h, body = self.c.post(
            f"/safety-walk/{walk_pk}/finding/{finding_pk}",
            {
                "form": "close",
                "closed_by": "Manager",
                "closed_date": "2027-01-12",
                "evidence": "Rail refitted",
            },
        )
        self.assertIn("2027-01-12", str(body))
        self.assertIn("2027-01-11", str(body))
        self.assertEqual(self.sql("SELECT closed_date FROM safety_findings"), [("",)])
