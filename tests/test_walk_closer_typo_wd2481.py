"""Closed safety-walk finding closer name typo corrected.

Hand calculation first (today 2027-01-11): walk SW-2481 on
2027-01-08, F-2481-A due 2027-01-09 closed 2027-01-09 by
Foremna2481 (correct Foreman2481, evidence Rail refitted2481),
F-2481-B due 2027-01-15 open. Open 1 / 2, closed share 50.00%.
Correcting the closer name with a reason leaves closed status,
date, evidence, counts and share standing; old name and reason
stay named; CSV reads Foreman2481. Blank, same name and no
reason are refused, nothing stored.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkCloserTypoWd2481Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site2481",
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
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-2481",
                "site_id": "1",
                "walk_date": "2027-01-08",
                "walked_by": "Manager2481",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        self.walk_pk = self.sql("SELECT id FROM safety_walks")[0][0]
        self.post_ok(
            f"/safety-walk/{self.walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-2481-A",
                "location": "Stairwell2481",
                "description": "Guardrail gap2481",
                "priority": "fix this week2481",
                "owner": "Foreman2481",
                "action_agreed": "Refit rail2481",
                "due_date": "2027-01-09",
            },
        )
        self.post_ok(
            f"/safety-walk/{self.walk_pk}",
            {
                "form": "add_finding",
                "finding_id": "F-2481-B",
                "location": "Exit route2481",
                "description": "Blocked exit2481",
                "priority": "fix this week2481",
                "owner": "Foreman2481",
                "action_agreed": "Clear route2481",
                "due_date": "2027-01-15",
            },
        )
        self.finding_pk = self.sql(
            "SELECT id FROM safety_findings WHERE finding_id='F-2481-A'"
        )[0][0]
        self.post_ok(
            f"/safety-walk/{self.walk_pk}/finding/{self.finding_pk}",
            {
                "form": "close",
                "closed_by": "Foremna2481",
                "closed_date": "2027-01-09",
                "evidence": "Rail refitted2481",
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

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "location": "Stairwell2481",
            "description": "Guardrail gap2481",
            "priority": "fix this week2481",
            "owner": "Foreman2481",
            "action_agreed": "Refit rail2481",
            "due_date": "2027-01-09",
            "closed_by": "Foreman2481",
            "reason": "closer name misspelled on the walk sheet",
            "actor": "Manager2481",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(
            f"/safety-walk/{self.walk_pk}/finding/{self.finding_pk}", fields
        )
        return status, str(body)

    def test_closer_typo_corrected_closed_stands(self) -> None:
        for over, needle in (
            ({"closed_by": ""}, "closed_by is empty"),
            ({"closed_by": "Foremna2481"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertEqual(
                self.sql(
                    "SELECT closed_by FROM safety_findings WHERE finding_id='F-2481-A'"
                ),
                [("Foremna2481",)],
            )
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok(f"/safety-walk/{self.walk_pk}")
        self.assertIn("2027-01-09 by Foreman2481", page)
        self.assertIn("Foremna2481", page)
        self.assertIn("closer name misspelled on the walk sheet", page)
        self.assertIn("1 open / 2 findings", page)
        self.assertIn("closed share: 50.00%", page)
        self.assertEqual(
            self.sql(
                "SELECT closed_by, closed_date, evidence FROM safety_findings "
                "WHERE finding_id='F-2481-A'"
            ),
            [("Foreman2481", "2027-01-09", "Rail refitted2481")],
        )
        self.assertIn("Foreman2481", self.get_ok("/safety-walk.csv"))


if __name__ == "__main__":
    unittest.main()
