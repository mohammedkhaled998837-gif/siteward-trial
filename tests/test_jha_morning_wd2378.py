"""JHA past its entered review-due date stays named on Today.

Hand first, today 2027-01-11:
- JHA-2378 review due entered 2027-01-08, signed 2027-01-07
  -> 3 days overdue review.
- JHA3-2378 review due 2027-01-09 -> 2 days overdue review.
- JHA2-2378 review due 2027-01-20 -> not overdue, absent.
Reopening the app keeps both named; revising JHA-2378 on
2027-01-11 with new review due 2027-02-10 clears only it
(revision 2 draft named on its page), JHA3-2378 stays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaMorningWd2378Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2378",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def jha(self, jha_id: str, task: str, due: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": "1",
                "task": task,
                "location": "Level 3 deck2378",
                "prepared_by": "Dina2378",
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
                "step": "Work at deck edge2378",
                "hazard": "Fall from edge2378",
                "control_kind": "engineering",
                "controls": "Guardrail on all open edges2378",
                "responsible": "Foreman2378",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Rana2378",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck2378",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Omar2378", "sign_date": "2027-01-07"},
        )
        return pk

    def test_overdue_jha_review_named_on_today(self) -> None:
        pk = self.jha("JHA-2378", "Deck pour2378", "2027-01-08")
        self.jha("JHA2-2378", "Roof work2378", "2027-01-20")
        self.jha("JHA3-2378", "Scaffold erect2378", "2027-01-09")
        # The JHA list itself flags 2 overdue reviews.
        self.assertIn("overdue review: 2", self.get_ok("/jha"))
        today = self.get_ok("/")
        self.assertIn("JHA reviews overdue", today)
        self.assertIn("JHA-2378", today)
        self.assertIn("Deck pour2378", today)
        self.assertIn("Alpha Yard2378", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("3 days overdue", today)
        self.assertIn("JHA3-2378", today)
        self.assertIn("2 days overdue", today)
        self.assertNotIn("JHA2-2378", today)
        # Reopening the app keeps them named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        self.assertIn("JHA-2378", today)
        self.assertIn("JHA3-2378", today)
        # Revising JHA-2378 with a new entered due date clears only it.
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "Review walked2378",
                "revised_by": "Dina2378",
                "revised_date": "2027-01-11",
                "review_due_date": "2027-02-10",
            },
        )
        detail = self.get_ok(f"/jha/{pk}")
        self.assertIn("revision 2", detail)
        self.assertIn("2027-02-10", detail)
        today = self.get_ok("/")
        self.assertNotIn("JHA-2378", today.replace("JHA3-2378", ""))
        self.assertIn("JHA3-2378", today)
        self.assertIn("2 days overdue", today)


if __name__ == "__main__":
    unittest.main()
