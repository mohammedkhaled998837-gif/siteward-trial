"""JHA signer typo corrected on a signed analysis (wd2489).

Hand calculation first (today 2027-01-11): JHA-2489 prepared
2027-01-05 by Dana2489, one step, reviewed by Omar2489 on
2027-01-06, signed 2027-01-07 by "Mnoa2489" (typo for
Mona2489), review due 2027-04-05. Standing: signed, revision 1,
steps 1, overdue review 0. Correcting only the signer spelling
with a written reason leaves status, revision, preparer,
reviewer, dates and due date standing, names old -> new and the
reason in the history, and the CSV carries Mona2489. Blank,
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


class JhaSignerTypo2489Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Deck Site2489",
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
                "jha_id": "JHA-2489",
                "site_id": "1",
                "task": "Deck pour2489",
                "location": "North deck2489",
                "prepared_by": "Dana2489",
                "prepared_date": "2027-01-05",
                "review_due_date": "2027-04-05",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "add_step",
                "step": "Place concrete2489",
                "hazard": "Fall from deck2489",
                "control_kind": "engineering",
                "controls": "Guardrail2489",
                "responsible": "Omar2489",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "review",
                "reviewer": "Omar2489",
                "review_date": "2027-01-06",
                "review_notes": "Checked2489",
            },
        )
        self.post_ok(
            "/jha/1",
            {
                "form": "sign",
                "signer": "Mnoa2489",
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
            "form": "correct_signer",
            "signer": "Mona2489",
            "reason": "name misspelled2489",
        }
        fields.update(over)
        status, _h, body = self.c.post("/jha/1", fields)
        return status, str(body)

    def test_signer_typo_corrected_signoff_stands(self) -> None:
        page = self.get_ok("/jha/1")
        self.assertIn("Signed by Mnoa2489 on 2027-01-07", page)
        self.assertIn("Status: <b>signed</b> (revision 1)", page)

        for over, needle in (
            ({"signer": ""}, "signer is empty"),
            ({"signer": "Mnoa2489"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn("Signed by Mnoa2489", self.get_ok("/jha/1"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/jha/1")
        self.assertIn("Signed by Mona2489 on 2027-01-07", page)
        self.assertIn("Status: <b>signed</b> (revision 1)", page)
        self.assertIn("Prepared by Dana2489 on 2027-01-05", page)
        self.assertIn("Reviewed by Omar2489 on 2027-01-06", page)
        self.assertIn("Review due 2027-04-05", page)
        self.assertNotIn("overdue review", page)
        self.assertIn("Mnoa2489", page)  # old name in history
        self.assertIn("name misspelled2489", page)
        csv_body = self.get_ok("/jha/1.csv")
        self.assertIn("Mona2489", csv_body)
        # wd2590: the old name is now named in the CSV correction_note
        # column with its reason; no number changed.
        self.assertIn("Mnoa2489", csv_body)
        self.assertIn("correction_note", csv_body.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
