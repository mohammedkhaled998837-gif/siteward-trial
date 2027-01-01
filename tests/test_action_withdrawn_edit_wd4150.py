"""Withdrawn corrective action edit refused until restored (wd4150).

Worked figures first (today 2027-01-11): one open corrective
action "Refit guard4150" at Alpha Yard4150, owner written
"Omarr4150", due 2027-01-20. It is withdrawn with the reason
"duplicate4150", so it stands withdrawn and counts nowhere open.
Editing the owner to "Omar4150" while withdrawn must be refused
by name, naming the withdraw reason, with the owner and status
standing and no edited history line. After restoring it, the
same edit records once: owner Omar4150, status open, due
2027-01-20, exactly one edited history line.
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
    "title": "Refit guard4150",
    "description": "",
    "site_id": "1",
    "owner": "Omarr4150",
    "due_date": "2027-01-20",
}
CORRECTED = dict(RECORDED, owner="Omar4150")


class ActionWithdrawnEditWd4150Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Action Co4150",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard4150",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post("/actions/new", RECORDED)
        self.action = self.sql("SELECT id FROM actions")[0][0]
        self.post(f"/actions/{self.action}/withdraw", {"reason": "duplicate4150"})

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

    def test_withdrawn_edit_refused_until_restored(self) -> None:
        self.assertEqual(
            self.row(), ("Refit guard4150", "Omarr4150", "2027-01-20", "withdrawn")
        )
        _status, _h, body = self.c.post(f"/actions/{self.action}/edit", CORRECTED)
        self.assertIn("withdrawn", str(body).lower())
        self.assertIn("duplicate4150", str(body))
        self.assertEqual(self.edits(), [])
        self.assertEqual(
            self.row(), ("Refit guard4150", "Omarr4150", "2027-01-20", "withdrawn")
        )

        self.post(f"/actions/{self.action}/restore", {})
        self.post(f"/actions/{self.action}/edit", CORRECTED)
        self.assertEqual(len(self.edits()), 1)
        self.assertEqual(
            self.row(), ("Refit guard4150", "Omar4150", "2027-01-20", "open")
        )


if __name__ == "__main__":
    unittest.main()
