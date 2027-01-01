"""Action correction resubmitted with the recorded values.

Worked figures first (today 2027-01-11): one open corrective
action "Refit guard2850" at Alpha Yard2850, owner Omarr2850, due
2027-01-20, so it is open and not yet due. Sending the edit form
back with exactly those values changes nothing, so it is refused
by name and no history line is written. The real correction
(owner Omarr2850 -> Omar2850) writes exactly one history line;
sending that same form again is refused the same way, the history
stays one line, and the action still stands open, due 2027-01-20,
owner Omar2850.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

RECORDED = {
    "title": "Refit guard2850",
    "description": "",
    "site_id": "1",
    "owner": "Omarr2850",
    "due_date": "2027-01-20",
}
CORRECTED = dict(RECORDED, owner="Omar2850")


class ActionSameCorrectionWd2850Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Action Co2850",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2850",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post("/actions/new", RECORDED)
        self.action = self.sql("SELECT id FROM actions")[0][0]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body))

    def edits(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT detail FROM action_history WHERE action_id=? "
            "AND event='edited / reassigned'",
            (self.action,),
        )

    def row(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT title, owner, due_date, status FROM actions WHERE id=?",
            (self.action,),
        )[0]

    def test_same_correction_refused_history_once(self) -> None:
        # The recorded values sent back unchanged: refused, no history.
        status, _h, body = self.c.post(f"/actions/{self.action}/edit", RECORDED)
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("already stands", body)
        self.assertEqual(self.edits(), [])
        self.assertEqual(
            self.row(), ("Refit guard2850", "Omarr2850", "2027-01-20", "open")
        )
        # The real correction: owner only, one history line.
        self.post(f"/actions/{self.action}/edit", CORRECTED)
        self.assertEqual(len(self.edits()), 1)
        self.assertIn("Omarr2850", self.edits()[0][0])
        self.assertIn("Omar2850", self.edits()[0][0])
        # The same form again: refused, history stays one line.
        status, _h, body = self.c.post(f"/actions/{self.action}/edit", CORRECTED)
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("already stands", body)
        self.assertEqual(len(self.edits()), 1)
        self.assertEqual(
            self.row(), ("Refit guard2850", "Omar2850", "2027-01-20", "open")
        )


if __name__ == "__main__":
    unittest.main()
