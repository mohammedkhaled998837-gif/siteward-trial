"""Closed action evidence-note typo corrected (main2310-site-19).

Hand numbers first (today pinned 2027-01-11): site Alpha2319
opened 2026-12-01; hazard HZ-2319 reported 2027-01-06 and
converted the same day to action #1, owner Omar2319, due
2027-01-10; closed 2027-01-09 verified by Mona2319 with the
evidence note typed "Guardrail refitted bay 3" for bay 8.
Standing: hazard converted 1, open 0; action closed
2027-01-09, one day before due. Correcting only the note with
a reason leaves status, closed date and verifier standing and
names bay 3 -> bay 8 in the history. Blank, identical and
reasonless corrections are refused and store nothing; an open
action has no evidence note to correct. Before the fix the
only route was reopen, which clears the closure record.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionEvidenceNoteTypoMain2310s19Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 6)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2319",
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
            "/hazards",
            {
                "report_id": "HZ-2319",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-06",
                "reporter": "Mona2319",
                "location": "Bay 8",
                "description": "Guardrail missing2319",
                "immediate_action": "Bay closed2319",
            },
        )
        self.post_ok(
            "/hazards/1/convert",
            {
                "title": "Refit guardrail2319",
                "owner": "Omar2319",
                "due_date": "2027-01-10",
            },
        )
        self.today = date(2027, 1, 9)
        self.post_ok(
            "/actions/1",
            {
                "form": "close",
                "evidence_note": "Guardrail refitted bay 3",
                "verified_by": "Mona2319",
            },
        )
        self.today = date(2027, 1, 11)
        self.post_ok(
            "/actions/new",
            {
                "title": "Paint gate2319",
                "site_id": "1",
                "owner": "Sara2319",
                "due_date": "2027-01-20",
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

    def correct(self, action: int = 1, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_evidence_note",
            "evidence_note": "Guardrail refitted bay 8",
            "reason": "bay mistyped2319",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/actions/{action}", fields)
        return status, str(body)

    def test_evidence_note_typo_corrected_closure_stands(self) -> None:
        page = self.get_ok("/actions/1")
        self.assertIn("Closed 2027-01-09, verified by Mona2319", page)
        self.assertIn("Evidence: Guardrail refitted bay 3", page)
        self.assertIn("Correct evidence note", page)
        register = self.get_ok("/hazards")
        self.assertIn("0 open, 1 converted", register)

        for over, needle in (
            ({"evidence_note": ""}, "evidence_note is empty"),
            ({"evidence_note": "Guardrail refitted bay 3"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn(
                "Evidence: Guardrail refitted bay 3", self.get_ok("/actions/1")
            )

        _status, body = self.correct(action=2)
        self.assertIn("open", body)
        self.assertIn("Status: open", self.get_ok("/actions/2"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/actions/1")
        self.assertIn("Closed 2027-01-09, verified by Mona2319", page)
        self.assertIn("Evidence: Guardrail refitted bay 8", page)
        self.assertIn("Status: closed", page)
        self.assertIn("Guardrail refitted bay 3", page)  # old note in history
        self.assertIn("bay mistyped2319", page)
        self.assertIn("0 open, 1 converted", self.get_ok("/hazards"))


if __name__ == "__main__":
    unittest.main()
