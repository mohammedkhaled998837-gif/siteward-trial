"""A JHA revision cannot be reviewed or signed before it was revised.

Hand numbers first (today 2027-06-20): site opened 2027-06-01;
JHA-1210S12 prepared 2027-06-02, one step, reviewed 2027-06-03,
signed 2027-06-04, revised 2027-06-10 into revision 2 (draft).
A review of revision 2 dated 2027-06-09 is one day before the
revision existed, so it is refused naming revised_date 2027-06-10
and the analysis stays draft with no reviewer. A review dated
2027-06-10, the revision day itself, stands. A sign-off dated
2027-06-09 is likewise refused; 2027-06-11 stands signed.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaRevisionReviewFloorTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 6, 20)))
        self.post_ok(
            "/sites",
            {
                "name": "Revision Site1210S12",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-06-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-1210S12",
                "site_id": "1",
                "task": "Deck pour",
                "location": "Level 3 deck",
                "prepared_by": "Dina1210S12",
                "prepared_date": "2027-06-02",
                "review_due_date": "2027-09-10",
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
                "controls": "Guardrail on all open edges",
                "responsible": "Foreman1210S12",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rana1210S12",
                "review_date": "2027-06-03",
                "review_notes": "Walked the deck",
            },
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar1210S12", "sign_date": "2027-06-04"},
        )
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "revise",
                "reason": "Pump position moved",
                "revised_by": "Dina1210S12",
                "revised_date": "2027-06-10",
                "review_due_date": "2027-09-10",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query).fetchall()
        finally:
            conn.close()

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def state(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT status, revision, reviewer, review_date, signer, sign_date "
            "FROM job_hazard_analyses"
        )

    def test_revision_review_and_sign_floor_at_revised_date(self) -> None:
        self.assertEqual(self.state(), [("draft", 2, "", "", "", "")])

        _s, _h, body = self.c.post(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rana1210S12",
                "review_date": "2027-06-09",
                "review_notes": "Re-walked after pump move",
            },
        )
        self.assertIn("2027-06-09", body)
        self.assertIn("revised_date 2027-06-10", body)
        self.assertEqual(self.state(), [("draft", 2, "", "", "", "")])
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM jha_history WHERE event='reviewed'"),
            [(1,)],
        )

        # The revision day itself stands.
        self.post_ok(
            f"/jha/{self.pk}",
            {
                "form": "review",
                "reviewer": "Rana1210S12",
                "review_date": "2027-06-10",
                "review_notes": "Re-walked after pump move",
            },
        )
        self.assertEqual(
            self.state(), [("reviewed", 2, "Rana1210S12", "2027-06-10", "", "")]
        )

        _s, _h, body = self.c.post(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar1210S12", "sign_date": "2027-06-09"},
        )
        self.assertIn("2027-06-09", body)
        self.assertEqual(
            self.state(), [("reviewed", 2, "Rana1210S12", "2027-06-10", "", "")]
        )

        self.post_ok(
            f"/jha/{self.pk}",
            {"form": "sign", "signer": "Omar1210S12", "sign_date": "2027-06-11"},
        )
        self.assertEqual(
            self.state(),
            [("signed", 2, "Rana1210S12", "2027-06-10", "Omar1210S12", "2027-06-11")],
        )


if __name__ == "__main__":
    unittest.main()
