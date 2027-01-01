"""Signed JHA location typo corrected, sign-off stands.

Hand calculation first (today 2027-01-11): JHA-2495 prepared
2027-01-04 by Dana2495, task Deck pour, location typed
"Level 3 dcek2495" (correct "Level 3 deck2495"), 2 steps, reviewed
2027-01-06 by Rana2495, signed 2027-01-07 by Omar2495, review due
2027-04-10, signed, revision 1. Correcting the spelling with a
reason leaves status, revision, task, names, dates, due date and
the 2 steps unchanged; old location and reason are named in the
history; CSV carries the corrected location on both rows. Blank,
same location and no reason are refused by name, nothing stored.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaLocationTypo2495Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2495",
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
                "jha_id": "JHA-2495",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level 3 dcek2495",
                "prepared_by": "Dana2495",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-04-10",
            },
        )
        self.pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])
        for step, hazard, kind, controls in (
            ("Work at deck edge", "Fall from edge", "engineering", "Guardrail"),
            ("Screed concrete", "Skin contact", "ppe", "Gloves and boots"),
        ):
            self.post_ok(
                f"/jha/{self.pk}",
                {
                    "form": "add_step",
                    "step": step,
                    "hazard": hazard,
                    "control_kind": kind,
                    "controls": controls,
                    "responsible": "Foreman2495",
                },
            )
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rana2495",
                "review_date": "2027-01-06",
                "review_notes": "Walked the deck",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar2495", "sign_date": "2027-01-07"},
        )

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def row(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT status, revision, task, location, prepared_by, "
            "reviewer, review_date, signer, sign_date, review_due_date "
            "FROM job_hazard_analyses"
        )[0]

    def test_location_typo_corrected_signoff_stands(self) -> None:
        before = (
            "signed",
            1,
            "Deck pour",
            "Level 3 dcek2495",
            "Dana2495",
            "Rana2495",
            "2027-01-06",
            "Omar2495",
            "2027-01-07",
            "2027-04-10",
        )
        self.assertEqual(self.row(), before)
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "correct_location",
                "location": "Level 3 deck2495",
                "reason": "Location misspelled at preparation",
                "actor": "Dana2495",
                "event_date": "2027-01-11",
            },
        )
        after = list(before)
        after[3] = "Level 3 deck2495"
        self.assertEqual(self.row(), tuple(after))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM jha_steps"), [(2,)])
        detail = self.get_ok(f"/jha/{self.pk}")
        self.assertIn("Level 3 deck2495", detail)
        self.assertIn("Level 3 dcek2495", detail)  # old location in history
        self.assertIn("Location misspelled at preparation", detail)
        rows = list(csv.DictReader(io.StringIO(self.get_ok(f"/jha/{self.pk}.csv"))))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["location"] == "Level 3 deck2495" for r in rows))
        self.assertTrue(all(r["status"] == "signed" for r in rows))

        # Blank, same location and no reason refused, nothing stored.
        for fields, refusal in (
            ({"location": "", "reason": "x"}, "location is empty"),
            (
                {"location": "Level 3 deck2495", "reason": "x"},
                "already the recorded location",
            ),
            ({"location": "Level 4 deck2495", "reason": ""}, "reason is empty"),
        ):
            _s, _h, body = self.c.post(
                f"/jha/{self.pk}",
                dict(
                    fields,
                    form="correct_location",
                    actor="Dana2495",
                    event_date="2027-01-11",
                ),
            )
            self.assertIn(refusal, body)
            self.assertEqual(self.row(), tuple(after))


if __name__ == "__main__":
    unittest.main()
