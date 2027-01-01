"""JHA prepared-by typo corrected on a signed analysis (wd2480).

Hand calculation first (today 2027-01-11): JHA-2480 prepared
2027-01-05 by "Danna2480" (typo for Dana2480), one step,
reviewed by Omar2480 on 2027-01-06, signed by Mona2480 on
2027-01-07, review due 2027-04-05. Standing: signed, revision
1, steps 1, overdue review 0. Correcting only the preparer
name with a written reason leaves status, revision, reviewer,
signer, dates and due date standing, names old -> new and the
reason in the history, and the CSV carries Dana2480. Blank,
same name and no reason are refused by name and store nothing.
Before the fix the only route was revise, which opens a new
draft and clears the review and sign-off for a spelling error.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class JhaPreparedTypo2480Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Deck Site2480",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/jha",
            {
                "jha_id": "JHA-2480",
                "site_id": "1",
                "task": "Deck pour2480",
                "location": "North deck2480",
                "prepared_by": "Danna2480",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "add_step",
                "step": "Place concrete2480",
                "hazard": "Fall from deck2480",
                "control_kind": "engineering",
                "controls": "Guardrail2480",
                "responsible": "Omar2480",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "review",
                "reviewer": "Omar2480",
                "review_date": "2027-01-06",
                "review_notes": "Checked2480",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "sign",
                "signer": "Mona2480",
                "sign_date": "2027-01-07",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_prepared_by",
            "prepared_by": "Dana2480",
            "reason": "name misspelled2480",
        }
        fields.update(over)
        status, _h, body = self.c.post("/jha/1", fields)
        return status, str(body)

    def test_prepared_typo_corrected_signoff_stands(self) -> None:
        page = self.get_ok("/jha/1")
        self.assertIn("Prepared by Danna2480 on 2027-01-05", page)
        self.assertIn("Status: <b>signed</b> (revision 1)", page)

        for over, needle in (
            ({"prepared_by": ""}, "prepared_by is empty"),
            ({"prepared_by": "Danna2480"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn("Prepared by Danna2480", self.get_ok("/jha/1"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/jha/1")
        self.assertIn("Prepared by Dana2480 on 2027-01-05", page)
        self.assertIn("Status: <b>signed</b> (revision 1)", page)
        self.assertIn("Reviewed by Omar2480 on 2027-01-06", page)
        self.assertIn("Signed by Mona2480 on 2027-01-07", page)
        self.assertIn("Review due 2027-04-05", page)
        self.assertNotIn("overdue review", page)
        self.assertIn("Danna2480", page)  # old name in history
        self.assertIn("name misspelled2480", page)
        csv_body = self.get_ok("/jha/1.csv")
        self.assertIn("Dana2480", csv_body)
        # wd2590: the old name is now named in the CSV correction_note
        # column with its reason; no number changed.
        self.assertIn("Danna2480", csv_body)
        self.assertIn("correction_note", csv_body.splitlines()[0])
        self.assertIn("signed,1,Dana2480,2027-01-05,Omar2480", csv_body)


if __name__ == "__main__":
    unittest.main()
