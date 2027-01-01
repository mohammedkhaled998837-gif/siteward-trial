"""Hand: today 2027-01-11; walk SW-2454 on 2027-01-05.
F-2454-A due 2027-01-11 open = due today, named on Today.
F-2454-B due 2027-01-12 open = absent.
F-2454-C due 2027-01-10 open = 1 day overdue, overdue card only.
Closing A with evidence 2027-01-11 clears only A; C stays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkActionDueToday2454Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2454",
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

    def card(self, title: str) -> str:
        today = self.get("/")
        start = today.find(title)
        self.assertGreaterEqual(start, 0, today[-500:])
        end = today.find("<div class='card'>", start)
        return today[start : end if end > start else len(today)]

    def finding(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "add_finding",
            "finding_id": "F-2454-A",
            "location": "Stairwell2454",
            "description": "Guardrail gap2454",
            "priority": "fix today2454",
            "owner": "Omar2454",
            "action_agreed": "Refit guard2454",
            "due_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_due_today_named_until_closed(self) -> None:
        self.post(
            "/safety-walk",
            {
                "walk_id": "SW-2454",
                "site_id": "1",
                "walk_date": "2027-01-05",
                "walked_by": "Manager2454",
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
                finding_id="F-2454-B",
                location="Exit route2454",
                description="Sign faded2454",
                owner="Lina2454",
                action_agreed="Replace sign2454",
                due_date="2027-01-12",
            ),
        )
        self.post(
            f"/safety-walk/{walk_pk}",
            self.finding(
                finding_id="F-2454-C",
                location="Ramp2454",
                description="Edge worn2454",
                owner="Sara2454",
                action_agreed="Repair edge2454",
                due_date="2027-01-10",
            ),
        )
        due = self.card("Safety walk actions due today")
        self.assertIn("F-2454-A", due)
        self.assertIn("Refit guard2454", due)
        self.assertIn("Omar2454", due)
        self.assertIn("2027-01-11", due)
        self.assertNotIn("F-2454-B", due)
        self.assertNotIn("F-2454-C", due)
        overdue = self.card("Safety walk actions overdue")
        self.assertIn("F-2454-C", overdue)
        self.assertIn("1 day overdue", overdue)
        self.assertNotIn("F-2454-A", overdue)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("F-2454-A", self.card("Safety walk actions due today"))

        conn = sqlite3.connect(self.db)
        a_pk = conn.execute(
            "SELECT id FROM safety_findings WHERE finding_id='F-2454-A'"
        ).fetchone()[0]
        conn.close()
        self.post(
            f"/safety-walk/{walk_pk}/finding/{a_pk}",
            {
                "form": "close",
                "closed_by": "Manager2454",
                "closed_date": "2027-01-11",
                "evidence": "Guard refitted2454",
            },
        )
        self.assertNotIn("F-2454-A", self.card("Safety walk actions due today"))
        self.assertIn("F-2454-C", self.card("Safety walk actions overdue"))
