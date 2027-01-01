"""Restoring/correcting a safety walk into an identical live one refused.

Hand calculation first (today 2027-01-11): SW-64000 on 2027-01-08,
walked by Mona64000, area Levels64000, notes weekly64000: live 1.
Withdraw it and re-record the same walk as SW-64000C: live 1,
withdrawn 1. Restoring SW-64000 must be refused naming SW-64000C
and live stays 1. A different walk SW-64000E walked by Omar64000
stands: live 2; correcting its walked_by to Mona64000 would make
it identical to SW-64000C, so refused naming SW-64000C. Withdraw
SW-64000C, then restoring SW-64000 stands: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkRestoreDuplicateWd64000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site64000",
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

    def counts(self) -> tuple[int, int]:
        live = self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=0")[0][0]
        gone = self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=1")[0][0]
        return int(live), int(gone)

    def pk(self, walk_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM safety_walks WHERE walk_id='{walk_id}'")[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "walk_id": "SW-64000",
            "site_id": "1",
            "walk_date": "2027-01-08",
            "walked_by": "Mona64000",
            "area": "Levels64000",
            "notes": "weekly64000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/safety-walk", fields)
        return str(status), str(body)

    def act(self, walk_id: str, form: str, **over: str) -> tuple[str, str]:
        fields = {
            "form": form,
            "reason": "entered twice64000",
            "actor": "Mona64000",
            "event_date": "2027-01-10",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/safety-walk/{self.pk(walk_id)}", fields)
        return str(status), str(body)

    def test_restore_and_correct_into_identical_live_refused(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 0))

        self.act("SW-64000", "withdraw")
        self.assertEqual(self.counts(), (0, 1))

        status, _body = self.create(walk_id="SW-64000C")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 1))

        _status, body = self.act("SW-64000", "restore", reason="sheet confirmed64000")
        self.assertIn("SW-64000C", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.counts(), (1, 1))

        status, _body = self.create(walk_id="SW-64000E", walked_by="Omar64000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))

        _status, body = self.act(
            "SW-64000E",
            "correct",
            reason="name fixed64000",
            walk_date="2027-01-08",
            walked_by="Mona64000",
            area="Levels64000",
            notes="weekly64000",
        )
        self.assertIn("SW-64000C", body)
        self.assertIn("already recorded", body)
        walked_by = self.sql(
            "SELECT walked_by FROM safety_walks WHERE walk_id='SW-64000E'"
        )[0][0]
        self.assertEqual(walked_by, "Omar64000")
        self.assertEqual(self.counts(), (2, 1))

        self.act("SW-64000C", "withdraw")
        self.assertEqual(self.counts(), (1, 2))

        status, _body = self.act("SW-64000", "restore", reason="sheet confirmed64000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))


if __name__ == "__main__":
    unittest.main()
