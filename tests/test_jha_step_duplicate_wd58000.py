"""Identical JHA step resubmitted is refused, counts stand.

Hand calculation first (today 2027-01-11):
- JHA-58000 "Deck pour58000" prepared 2027-01-04, review due
  2027-04-10. Step 1 "Work at deck edge58000", hazard "Fall
  from edge58000", engineering, "Guardrail58000 on all open
  edges", responsible "Mona 58000": steps 1.
- Reviewed 2027-01-06 by Rana58000: status reviewed, steps 1.
- Re-adding the same step respelled (lowercase, double spaces)
  must be refused naming step 1; steps stay 1 and status stays
  reviewed — a duplicate must not knock a reviewed analysis
  back to draft.
- A different step "Pump concrete58000" stands: steps 2, and
  adding it after review returns status to draft.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

STEP = {
    "form": "add_step",
    "step": "Work at deck edge58000",
    "hazard": "Fall from edge58000",
    "control_kind": "engineering",
    "controls": "Guardrail58000 on all open edges",
    "responsible": "Mona 58000",
}


class JhaStepDuplicateWd58000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Site58000",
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
                "jha_id": "JHA-58000",
                "site_id": "1",
                "task": "Deck pour58000",
                "location": "Level 3 deck58000",
                "prepared_by": "Dina58000",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-04-10",
            },
        )
        self.pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])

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

    def steps_status(self) -> tuple[int, str]:
        steps = int(
            self.sql("SELECT COUNT(*) FROM jha_steps WHERE jha_id=?", (self.pk,))[0][0]
        )
        status = str(
            self.sql("SELECT status FROM job_hazard_analyses WHERE id=?", (self.pk,))[
                0
            ][0]
        )
        return steps, status

    def test_respelled_same_step_refused_counts_stand(self) -> None:
        self.post_ok(f"/jha/{self.pk}", STEP)
        self.assertEqual(self.steps_status(), (1, "draft"))
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rana58000",
                "review_date": "2027-01-06",
                "review_notes": "Checked58000",
            },
        )
        self.assertEqual(self.steps_status(), (1, "reviewed"))
        status, _h, body = self.c.post(
            f"/jha/{self.pk}",
            {
                "form": "add_step",
                "step": "work  at deck edge58000",
                "hazard": "fall  from edge58000",
                "control_kind": "engineering",
                "controls": "guardrail58000  on all open edges",
                "responsible": "mona  58000",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("step 1", body)
        self.assertEqual(self.steps_status(), (1, "reviewed"))
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "add_step",
                "step": "Pump concrete58000",
                "hazard": "Struck by pump hose58000",
                "control_kind": "engineering",
                "controls": "Hose whip checks58000",
                "responsible": "Omar58000",
            },
        )
        self.assertEqual(self.steps_status(), (2, "draft"))
