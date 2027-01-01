"""Restoring/correcting an orientation session into a duplicate (wd36000).

Hand calculation first (today 2027-01-11): session SO-36000, site 1,
company Steel36000 Ltd, date 2027-01-08, presenter Nadia36000,
topics "site rules, emergency assembly36000", notes "". Live
sessions 1. Withdraw SO-36000 and re-record the identical session
as SO-36000D: live still 1, because a withdrawn session does not
block. Restoring SO-36000 would then count the same session twice,
so it must be refused naming SO-36000D and live stays 1. A session
SO-36000C with presenter Layla36000 is different: live 2.
Correcting its presenter to Nadia36000 would make it identical to
the live SO-36000D, so that correction must be refused naming
SO-36000D, live stays 2 and the presenter stands Layla36000.
Correcting it to Mona36000 instead is accepted.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationRestoreDuplicateWd36000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Orientation Site36000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "session_id": "SO-36000",
            "site_id": "1",
            "company_name": "Steel36000 Ltd",
            "session_date": "2027-01-08",
            "presenter": "Nadia36000",
            "topics": "site rules, emergency assembly36000",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/subcontractor-orientation", fields)
        return str(status), str(body)

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM sub_orientation_sessions WHERE withdrawn=0")[
                0
            ][0]
        )

    def pk(self, session_id: str) -> int:
        return int(
            self.sql(
                "SELECT id FROM sub_orientation_sessions "
                f"WHERE session_id='{session_id}'"
            )[0][0]
        )

    def act(self, session_id: str, form: str, **over: str) -> tuple[str, str]:
        fields = {
            "form": form,
            "reason": "sheet confirmed36000",
            "actor": "Nadia36000",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(
            f"/subcontractor-orientation/{self.pk(session_id)}", fields
        )
        return str(status), str(body)

    def test_restore_and_correct_into_duplicate_refused(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, _body = self.act("SO-36000", "withdraw")
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.create(session_id="SO-36000D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.act("SO-36000", "restore")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("SO-36000D", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(session_id="SO-36000C", presenter="Layla36000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        correct = {
            "company_name": "Steel36000 Ltd",
            "session_date": "2027-01-08",
            "topics": "site rules, emergency assembly36000",
            "notes": "",
        }
        status, body = self.act(
            "SO-36000C", "correct", presenter="Nadia36000", **correct
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("SO-36000D", body)
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql(
                "SELECT presenter FROM sub_orientation_sessions "
                "WHERE session_id='SO-36000C'"
            )[0][0],
            "Layla36000",
        )

        status, _body = self.act(
            "SO-36000C", "correct", presenter="Mona36000", **correct
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
