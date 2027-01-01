"""Hand: today 2027-01-11; walk SW-2382 on 2027-01-05;
F-2382-A due 2027-01-08 open = 3 days overdue named on Today;
F-2382-B due 2027-01-20 absent; closing A with evidence
2027-01-11 clears only A, B stays open, history dates exact."""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkActionMorning2382Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2382",
                "street_address": "1 Way",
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

    def post(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def finding(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_finding",
            "finding_id": "F-2382-A",
            "location": "Stairwell2382",
            "description": "Guardrail gap2382",
            "priority": "fix this week2382",
            "owner": "Omar2382",
            "action_agreed": "Refit guard2382",
            "due_date": "2027-01-08",
        }
        fields.update(over)
        return fields

    def test_overdue_walk_action_named_on_today_until_closed(self) -> None:
        self.post(
            "/safety-walk",
            {
                "walk_id": "SW-2382",
                "site_id": "1",
                "walk_date": "2027-01-05",
                "walked_by": "Manager2382",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        walk_pk = conn.execute("SELECT id FROM safety_walks").fetchone()[0]
        conn.close()
        self.post(f"/safety-walk/{walk_pk}", self.finding())
        self.post(
            f"/safety-walk/{walk_pk}",
            self.finding(
                finding_id="F-2382-B",
                location="Exit route2382",
                description="Sign faded2382",
                owner="Lina2382",
                action_agreed="Replace sign2382",
                due_date="2027-01-20",
            ),
        )
        register = self.get("/safety-walk")
        self.assertIn("overdue: 1", register)
        for _ in range(2):  # reopen keeps it
            today = self.get("/")
            self.assertIn("Safety walk actions overdue", today)
            self.assertIn("SW-2382", today)
            self.assertIn("F-2382-A", today)
            self.assertIn("Refit guard2382", today)
            self.assertIn("Omar2382", today)
            self.assertIn("Alpha Yard2382", today)
            self.assertIn("2027-01-05", today)
            self.assertIn("2027-01-08", today)
            self.assertIn("3 days overdue", today)
            self.assertNotIn("F-2382-B", today)
            self.assertNotIn("Replace sign2382", today)
            self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        conn = sqlite3.connect(self.db)
        a_pk = conn.execute(
            "SELECT id FROM safety_findings WHERE finding_id='F-2382-A'"
        ).fetchone()[0]
        conn.close()
        self.post(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "close",
                "closed_by": "Manager2382",
                "closed_date": "2027-01-11",
                "evidence": "Guard refitted2382",
            },
        )
        today = self.get("/")
        self.assertNotIn("F-2382-A", today)
        self.assertNotIn("Refit guard2382", today)
        detail = self.get(f"/safety-walk/{walk_pk}")
        self.assertIn("2027-01-05", detail)
        self.assertIn("F-2382-B", detail)
        self.assertIn("Replace sign2382", detail)
        self.assertIn("2027-01-20", detail)
        self.assertIn("overdue: 0", self.get("/safety-walk"))
