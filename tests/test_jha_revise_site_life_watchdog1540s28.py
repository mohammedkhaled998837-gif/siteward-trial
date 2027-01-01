"""JHA revision outside site life (watchdog1540s28).

Hand calculation first (today 2027-01-11): Alpha1540S28 opened
2026-12-01; JHA-1540S28 prepared 2027-01-05, one step, reviewed
2027-01-06, signed 2027-01-07, revision 1. The site closes
2027-01-08. Revising dated 2027-01-09 is refused naming
Alpha1540S28 and 2027-01-08; the analysis stays signed at
revision 1 with its signer. Revising dated 2027-01-08 (the
closure day) stands: draft, revision 2, signer cleared.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaReviseSiteLifeWatchdog1540s28Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1540S28",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def test_revise_after_closure_refused_closure_day_stands(self) -> None:
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-1540S28",
                "site_id": "1",
                "task": "Deck1540S28",
                "location": "Level1540S28",
                "prepared_by": "Mona1540S28",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        pk = int(self.sql("SELECT id FROM job_hazard_analyses")[0][0])
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Lift1540S28",
                "hazard": "Fall1540S28",
                "control_kind": "engineering",
                "controls": "Guardrail1540S28",
                "responsible": "Mona1540S28",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Omar1540S28",
                "review_date": "2027-01-06",
                "review_notes": "checked1540S28",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Dana1540S28", "sign_date": "2027-01-07"},
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1540S28"},
        )
        status, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "new method1540S28",
                "revised_by": "Mona1540S28",
                "revised_date": "2027-01-09",
                "review_due_date": "2027-04-05",
            },
        )
        self.assertFalse(str(status).startswith("303"), (status, str(body)[-400:]))
        self.assertIn("Alpha1540S28", str(body))
        self.assertIn("2027-01-08", str(body))
        self.assertEqual(
            self.sql(
                "SELECT status, revision, signer FROM job_hazard_analyses "
                f"WHERE id={pk}"
            ),
            [("signed", 1, "Dana1540S28")],
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "new method1540S28",
                "revised_by": "Mona1540S28",
                "revised_date": "2027-01-08",
                "review_due_date": "2027-04-05",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT status, revision, signer FROM job_hazard_analyses "
                f"WHERE id={pk}"
            ),
            [("draft", 2, "")],
        )


if __name__ == "__main__":
    unittest.main()
