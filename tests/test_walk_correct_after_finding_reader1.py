"""Correcting a walk date past its finding is refused (real-day).

Hand expectation, today 2027-01-20: walk 2027-01-10, finding F-1
due 2027-01-12 and closed 2027-01-11. Correcting the walk to
2027-01-13 would put both the due date and the closure before the
walk that found it, so it is refused naming F-1 and both dates and
the walk stays 2027-01-10. Correcting to 2027-01-11 (closure day,
due still after) records.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkCorrectAfterFindingReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 20)))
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

    def test_correct_walk_past_finding_refused(self) -> None:
        status, _h, _b = self.c.post(
            "/safety-walk",
            {
                "walk_id": "SW-1",
                "site_id": "1",
                "walk_date": "2027-01-10",
                "walked_by": "Manager",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]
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
        status, _h, _b = self.c.post(
            f"/safety-walk/{walk_pk}/finding/{finding_pk}",
            {
                "form": "close",
                "closed_by": "Manager",
                "closed_date": "2027-01-11",
                "evidence": "Rail refitted",
            },
        )
        self.assertTrue(status.startswith("303"), status)

        def correct(walk_date: str) -> tuple[str, str]:
            status, _h, body = self.c.post(
                f"/safety-walk/{walk_pk}",
                {
                    "form": "correct",
                    "walk_date": walk_date,
                    "walked_by": "Manager",
                    "area": "Levels 1-2",
                    "notes": "",
                    "reason": "date typed wrong",
                    "actor": "Manager",
                    "event_date": "2027-01-20",
                },
            )
            return status, str(body)

        _status, body = correct("2027-01-13")
        self.assertIn("F-1", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql("SELECT walk_date FROM safety_walks"), [("2027-01-10",)]
        )

        status, _body = correct("2027-01-11")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT walk_date FROM safety_walks"), [("2027-01-11",)]
        )
