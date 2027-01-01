"""JHA revision dated before its sign-off refused (real day).

Hand expectation, today pinned 2027-01-11: JHA prepared
2027-01-05, reviewed 2027-01-06, signed 2027-01-07. Revising
it with revised_date 2027-01-06 (the day before it was signed)
cannot have happened, so it is refused naming both dates and
the analysis stays signed revision 1. Revising on 2027-01-08
with review_due_date 2027-01-07 (already past on the day of
revision) is likewise refused, still signed revision 1.
Revising 2027-01-08 with review due 2027-05-10 records:
draft revision 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaReviseBeforeSignReader1Tests(unittest.TestCase):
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

    def test_revise_before_sign_refused(self):
        self.c.post(
            "/jha",
            {
                "jha_id": "JHA-REV",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level 3",
                "prepared_by": "Dina",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-10",
            },
        )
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
        self.c.post(
            f"/jha/{pk}",
            {"form": "review", "reviewer": "Rana", "review_date": "2027-01-06"},
        )
        self.c.post(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Omar", "sign_date": "2027-01-07"},
        )
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 1)],
        )

        _s, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "New pump",
                "revised_by": "Dina",
                "revised_date": "2027-01-06",
                "review_due_date": "2027-05-10",
            },
        )
        self.assertIn("2027-01-06", body)
        self.assertIn("2027-01-07", body)
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("signed", 1)],
        )

        _s, _h, body = self.c.post(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "New pump",
                "revised_by": "Dina",
                "revised_date": "2027-01-08",
                "review_due_date": "2027-01-07",
            },
        )
        self.assertIn("2027-01-07", body)
        self.assertIn("2027-01-08", body)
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
                "revised_date": "2027-01-08",
                "review_due_date": "2027-05-10",
            },
        )
        self.assertEqual(
            self.sql("SELECT status, revision FROM job_hazard_analyses"),
            [("draft", 2)],
        )
