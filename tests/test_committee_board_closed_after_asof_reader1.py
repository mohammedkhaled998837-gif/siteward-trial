"""Committee board reads decision closure at the entered date.

Hand expectation: one meeting on 2027-01-01 and one decision due
2027-01-05, converted to an action closed on 2027-02-10. Read at
2027-01-15, the decision was still open and 10 days past due, so
the board counts decisions 1, open 1, overdue 1. Read at the
closure date 2027-02-10, it counts decisions 1, open 0, overdue 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class CommitteeBoardClosedAfterAsofReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok("/sites", {"name": "Site Reader1", **SITE})
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-READER1",
                "site_id": "1",
                "meeting_date": "2027-01-01",
                "chair": "Dina",
                "cadence_days": "30",
                "notes": "",
            },
        )
        meeting = self.last_id("committee_meetings")
        self.post_ok(
            f"/committee/{meeting}",
            {
                "form": "decision",
                "decision": "Guard the press",
                "owner": "Nadia",
                "due_date": "2027-01-05",
            },
        )
        decision = self.last_id("committee_decisions")
        self.post_ok(
            f"/committee/{meeting}",
            {
                "form": "convert",
                "decision_id": str(decision),
                "title": "Guard the press",
                "owner": "Nadia",
                "due_date": "2027-01-05",
            },
        )
        action = self.last_id("actions")
        self.post_ok(
            f"/actions/{action}",
            {
                "form": "close",
                "evidence_note": "Guard fitted",
                "verified_by": "Vera",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def last_id(self, table: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(f"SELECT MAX(id) FROM {table}").fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_closure_after_asof_still_open_then(self) -> None:
        before = self.get_ok("/committee-board?asof=2027-01-15")
        self.assertIn("decisions: 1", before)
        self.assertIn("open decisions: 1", before)
        self.assertIn("overdue decisions: 1", before)

        at_closure = self.get_ok("/committee-board?asof=2027-02-10")
        self.assertIn("decisions: 1", at_closure)
        self.assertIn("open decisions: 0", at_closure)
        self.assertIn("overdue decisions: 0", at_closure)


if __name__ == "__main__":
    unittest.main()
