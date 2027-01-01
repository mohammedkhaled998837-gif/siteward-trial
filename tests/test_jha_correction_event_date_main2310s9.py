"""JHA correction event dates: not tomorrow, not before what they fix.

Hand numbers first (today 2027-01-11): JHA-2310S9 prepared
2027-01-05, reviewed 2027-01-06 by Rnaa2310S9, signed 2027-01-07,
1 step, history created/step added/reviewed/signed = 4 rows.
Correcting the reviewer spelling dated 2027-01-12 (tomorrow) or
2027-01-05 (before the review) is refused naming the dates,
nothing saved; dated 2027-01-06 (review day) it stands, history
5 rows. Correcting the location dated 2027-01-12 or 2027-01-04
(before preparation) is refused; dated today 2027-01-11 it
stands, history 6 rows, signed throughout.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaCorrectionEventDateMain2310S9Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S9",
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
                "jha_id": "JHA-2310S9",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level3-dcek2310S9",
                "prepared_by": "Dina2310S9",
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
                "responsible": "Foreman2310S9",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rnaa2310S9",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar2310S9", "sign_date": "2027-01-07"},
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

    def post_refused(self, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(f"/jha/{self.pk}", fields)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        return str(body)

    def history_count(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM jha_history")[0][0])

    def test_correction_event_date_not_future_not_before_what_it_fixes(self) -> None:
        self.assertEqual(self.history_count(), 4)
        reviewer = {
            "form": "correct_reviewer",
            "reviewer": "Rana2310S9",
            "reason": "Reviewer name misspelled at review",
            "actor": "Dina2310S9",
        }
        body = self.post_refused(dict(reviewer, event_date="2027-01-12"))
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        body = self.post_refused(dict(reviewer, event_date="2027-01-05"))
        self.assertIn("2027-01-05", body)
        self.assertIn("2027-01-06", body)
        self.assertEqual(
            self.sql("SELECT status, reviewer FROM job_hazard_analyses"),
            [("signed", "Rnaa2310S9")],
        )
        self.assertEqual(self.history_count(), 4)

        self.post_ok(f"/jha/{self.pk}", dict(reviewer, event_date="2027-01-06"))
        self.assertEqual(
            self.sql("SELECT status, reviewer FROM job_hazard_analyses"),
            [("signed", "Rana2310S9")],
        )
        self.assertEqual(self.history_count(), 5)

        location = {
            "form": "correct_location",
            "location": "Level 3 deck2310S9",
            "reason": "Location misspelled",
            "actor": "Dina2310S9",
        }
        body = self.post_refused(dict(location, event_date="2027-01-12"))
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        body = self.post_refused(dict(location, event_date="2027-01-04"))
        self.assertIn("2027-01-04", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(
            self.sql("SELECT location FROM job_hazard_analyses"),
            [("Level3-dcek2310S9",)],
        )
        self.assertEqual(self.history_count(), 5)

        self.post_ok(f"/jha/{self.pk}", dict(location, event_date="2027-01-11"))
        self.assertEqual(
            self.sql("SELECT status, location FROM job_hazard_analyses"),
            [("signed", "Level 3 deck2310S9")],
        )
        self.assertEqual(self.history_count(), 6)


if __name__ == "__main__":
    unittest.main()
