"""JHA review resubmitted with recorded values refused.

Hand calculation first (today 2027-01-11): JHA-5500 prepared
2027-01-05 by Dina5500, 1 step, reviewed 2027-01-06 by Rana5500
with notes "Walked the deck5500": status reviewed, revision 1,
steps 1, reviewed history lines 1. Resubmitting the identical
review form from a second window must be refused by name and the
history stays 1 line. A real re-review by Omar5500 on 2027-01-08
with new notes is accepted (history 2 lines); resubmitting that
identical form is refused again. Signing then works once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaReviewTwice5500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site5500",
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
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-5500",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level 3 deck",
                "prepared_by": "Dina5500",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-10",
            },
        )
        self.pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "add_step",
                "step": "Work at deck edge",
                "hazard": "Fall from edge",
                "control_kind": "engineering",
                "controls": "Guardrail",
                "responsible": "Foreman5500",
            },
        )
        self.review = {
            "form": "review",
            "reviewer": "Rana5500",
            "review_date": "2027-01-06",
            "review_notes": "Walked the deck5500",
        }
        self.post_ok(f"/jha/{self.pk}", dict(self.review))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def row(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT status, revision, reviewer, review_date, review_notes "
            "FROM job_hazard_analyses"
        )[0]

    def reviewed_lines(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM jha_history WHERE event='reviewed'")[0][0]
        )

    def test_identical_review_refused_real_rereview_accepted(self) -> None:
        self.assertEqual(
            self.row(),
            ("reviewed", 1, "Rana5500", "2027-01-06", "Walked the deck5500"),
        )
        self.assertEqual(self.reviewed_lines(), 1)
        status, _h, body = self.c.post(f"/jha/{self.pk}", dict(self.review))
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertIn("Rana5500", body)
        self.assertEqual(self.reviewed_lines(), 1)
        self.assertEqual(
            self.row(),
            ("reviewed", 1, "Rana5500", "2027-01-06", "Walked the deck5500"),
        )
        second = {
            "form": "review",
            "reviewer": "Omar5500",
            "review_date": "2027-01-08",
            "review_notes": "Rechecked rails5500",
        }
        self.post_ok(f"/jha/{self.pk}", dict(second))
        self.assertEqual(
            self.row(),
            ("reviewed", 1, "Omar5500", "2027-01-08", "Rechecked rails5500"),
        )
        self.assertEqual(self.reviewed_lines(), 2)
        status, _h, body = self.c.post(f"/jha/{self.pk}", dict(second))
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertEqual(self.reviewed_lines(), 2)
        self.post_ok(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar5500", "sign_date": "2027-01-09"},
        )
        self.assertEqual(self.row()[0], "signed")


if __name__ == "__main__":
    unittest.main()
