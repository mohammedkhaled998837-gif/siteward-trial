"""Closed action verifier name typo corrected (wd2489).

Hand calculation first (today 2027-01-11): action created
2027-01-05, due 2027-01-10, closed 2027-01-11 verified by
"Mnoa2489" (typo for Mona2489), evidence "Rail refitted2489".
Standing: closed, closed date 2027-01-11. Correcting only
the verifier name with a written reason leaves status, closed
date and evidence standing, names old -> new and the reason
in the history, and the verifier board CSV carries Mona2489.
Blank, same name and no reason are refused by name and store
nothing. Before the fix the only route was reopen, which
clears the verifier and evidence for a spelling error.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionVerifierTypoWd2489Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 5)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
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
            "/actions/new",
            {
                "title": "Refit rail2489",
                "site_id": "1",
                "owner": "Ana2489",
                "due_date": "2027-01-10",
            },
        )
        self.today = date(2027, 1, 11)
        self.post_ok(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Rail refitted2489",
                "verified_by": "Mnoa2489",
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
            "form": "correct_verified_by",
            "verified_by": "Mona2489",
            "reason": "name misspelled2489",
        }
        fields.update(over)
        status, _h, body = self.c.post("/actions/1", fields)
        return status, str(body)

    def test_verifier_typo_corrected_closure_stands(self) -> None:
        page = self.get_ok("/actions/1")
        self.assertIn("Closed 2027-01-11, verified by Mnoa2489", page)

        for over, needle in (
            ({"verified_by": ""}, "verified_by is empty"),
            ({"verified_by": "Mnoa2489"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn("verified by Mnoa2489", self.get_ok("/actions/1"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/actions/1")
        self.assertIn("Closed 2027-01-11, verified by Mona2489", page)
        self.assertIn("Evidence: Rail refitted2489", page)
        self.assertIn("Status: closed", page)
        self.assertIn("Mnoa2489", page)  # old name in history
        self.assertIn("name misspelled2489", page)
        csv_body = self.get_ok("/verifier-board.csv?asof=2027-01-11")
        self.assertIn("Mona2489", csv_body)
        self.assertNotIn("Mnoa2489", csv_body)


if __name__ == "__main__":
    unittest.main()
