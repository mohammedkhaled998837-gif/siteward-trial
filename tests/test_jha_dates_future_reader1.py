"""JHA prepared/review/sign/revise dated tomorrow refused (real day).

Hand expectation, today pinned 2027-01-11: a JHA prepared
2027-01-12 (tomorrow, the one-day typo) cannot have happened,
so it is refused naming the date and analyses stay exactly 0.
Prepared today records (1). Review, sign-off and revision each
dated 2027-01-12 are likewise refused naming the date, status
unchanged; dated today each records in turn.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

CREATE = {
    "jha_id": "JHA-FUT",
    "site_id": "1",
    "task": "Deck pour",
    "location": "Level 3",
    "prepared_by": "Dina",
    "review_due_date": "2027-04-10",
}


class JhaDatesFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "JHA Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_future_dates_refused(self):
        _s, _h, body = self.c.post("/jha", {**CREATE, "prepared_date": "2027-01-12"})
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM job_hazard_analyses"), [(0,)])

        status, _h, body = self.c.post(
            "/jha", {**CREATE, "prepared_date": "2027-01-11"}
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        pk = self.sql("SELECT id FROM job_hazard_analyses")[0][0]
        self.c.post(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Edge work",
                "hazard": "Fall",
                "control_kind": "engineering",
                "controls": "Guardrail",
                "responsible": "Foreman",
            },
        )

        _s, _h, body = self.c.post(
            f"/jha/{pk}",
            {"form": "review", "reviewer": "Rana", "review_date": "2027-01-12"},
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("draft",)]
        )
        self.c.post(
            f"/jha/{pk}",
            {"form": "review", "reviewer": "Rana", "review_date": "2027-01-11"},
        )

        _s, _h, body = self.c.post(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Omar", "sign_date": "2027-01-12"},
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(
            self.sql("SELECT status FROM job_hazard_analyses"), [("reviewed",)]
        )
        self.c.post(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Omar", "sign_date": "2027-01-11"},
        )

        _s, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "New pump",
                "revised_by": "Dina",
                "revised_date": "2027-01-12",
                "review_due_date": "2027-05-10",
            },
        )
        self.assertIn("2027-01-12", body)
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 1)],
        )
        self.c.post(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "New pump",
                "revised_by": "Dina",
                "revised_date": "2027-01-11",
                "review_due_date": "2027-05-10",
            },
        )
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("draft", 2)],
        )
