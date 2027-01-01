"""JHA review due today stays named on Today (wd2434).

Hand expectation, written before running. Today 2027-01-11.
JHA-2434 review due entered 2027-01-11: due today, not overdue,
named on Today until revised. JHA2-2434 due 2027-01-12: absent.
JHA3-2434 due 2027-01-10: 1 day overdue. Revising JHA-2434 on
2027-01-11 with new review due 2027-02-10 clears only it;
JHA3-2434 stays 1 day overdue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaReviewDueTodayWd2434Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2434",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def client(self) -> Client:
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def today(self, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def jha(self, jha_id: str, task: str, due: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": "1",
                "task": task,
                "location": "Level 3 deck2434",
                "prepared_by": "Dina2434",
                "prepared_date": "2027-01-04",
                "review_due_date": due,
            },
        )
        pk = int(
            self.sql(f"SELECT id FROM job_hazard_analyses WHERE jha_id='{jha_id}'")[0][
                0
            ]
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Work at deck edge2434",
                "hazard": "Fall from edge2434",
                "control_kind": "engineering",
                "controls": "Guardrail on all open edges2434",
                "responsible": "Foreman2434",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Rana2434",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck2434",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Omar2434", "sign_date": "2027-01-07"},
        )
        return pk

    def test_jha_review_due_today_named_on_today(self) -> None:
        pk = self.jha("JHA-2434", "Deck pour2434", "2027-01-11")
        self.jha("JHA2-2434", "Roof work2434", "2027-01-12")
        self.jha("JHA3-2434", "Scaffold erect2434", "2027-01-10")

        body = self.today()
        self.assertIn("JHA reviews due today", body)
        self.assertIn("JHA-2434", body)
        self.assertIn("Deck pour2434", body)
        self.assertIn("Alpha Yard2434", body)
        self.assertIn("review due today", body)
        self.assertNotIn("JHA2-2434", body)
        self.assertIn("JHA3-2434", body)
        self.assertIn("1 days overdue", body)

        body = self.today(self.client())
        self.assertIn("JHA-2434", body)

        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "Review walked2434",
                "revised_by": "Dina2434",
                "revised_date": "2027-01-11",
                "review_due_date": "2027-02-10",
            },
        )
        body = self.today()
        self.assertNotIn("JHA-2434", body.replace("JHA3-2434", ""))
        self.assertIn("JHA3-2434", body)
        self.assertIn("1 days overdue", body)


if __name__ == "__main__":
    unittest.main()
