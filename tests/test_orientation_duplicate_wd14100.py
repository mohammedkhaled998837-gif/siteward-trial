"""Identical live orientation session under a new id refused (wd14100).

Hand calculation first (today 2027-01-11): session SO-14100, site 1,
company Steel14100 Ltd, date 2027-01-08, presenter Nadia14100,
topics "site rules, emergency assembly14100", notes "". Live
sessions 1. Resubmitting the identical session as SO-14100B must be
refused naming SO-14100, live still 1: one session is not counted
twice. A different presenter, Layla14100, is accepted: live 2.
After withdrawing SO-14100, re-recording the identical session as
SO-14100D is accepted because a withdrawn session does not block:
live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class OrientationDuplicateWd14100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site14100",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "session_id": "SO-14100",
            "site_id": "1",
            "company_name": "Steel14100 Ltd",
            "session_date": "2027-01-08",
            "presenter": "Nadia14100",
            "topics": "site rules, emergency assembly14100",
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

    def test_identical_live_session_refused_counts_stand(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.create(session_id="SO-14100B")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("SO-14100", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(session_id="SO-14100C", presenter="Layla14100")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        pk = int(
            self.sql(
                "SELECT id FROM sub_orientation_sessions WHERE session_id='SO-14100'"
            )[0][0]
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice14100",
                "actor": "Nadia14100",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), 1)
        status, _body = self.create(session_id="SO-14100D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
