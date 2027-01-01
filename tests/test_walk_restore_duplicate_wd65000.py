"""Restoring/correcting a safety walk identical to a live one (wd65000).

Hand calculation first (today 2027-01-11): SW-65000 on 2027-01-08,
walked by Mona65000, area Levels 65000, notes weekly65000: live 1.
Withdraw it: live 0, withdrawn 1. Re-record the identical walk as
SW-65000C (a withdrawn walk does not block): live 1. Restoring
SW-65000 must be refused naming SW-65000C, live stays 1, withdrawn
stays 1. A different walk SW-65000E by Omar65000 stands: live 2;
correcting E into the identical walk must be refused naming
SW-65000C and E stays Omar65000. Withdraw SW-65000C: live 1;
restoring SW-65000 then stands: live 2, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkRestoreDuplicateWd65000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site65000",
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
        live = int(
            self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=0")[0][0]
        )
        withdrawn = int(
            self.sql("SELECT COUNT(*) FROM safety_walks WHERE withdrawn=1")[0][0]
        )
        return live, withdrawn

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
            "walk_id": "SW-65000",
            "site_id": "1",
            "walk_date": "2027-01-08",
            "walked_by": "Mona65000",
            "area": "Levels 65000",
            "notes": "weekly65000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/safety-walk", fields)
        return str(status), str(body)

    def act(self, walk_id: str, form: str, **over: str) -> tuple[str, str]:
        fields = {
            "form": form,
            "reason": f"{form}-reason65000",
            "actor": "Layla65000",
            "event_date": "2027-01-10",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/safety-walk/{self.pk(walk_id)}", fields)
        return str(status), str(body)

    def test_restore_and_correct_into_live_identical_refused(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 0))

        self.act("SW-65000", "withdraw")
        self.assertEqual(self.counts(), (0, 1))

        status, _body = self.create(walk_id="SW-65000C")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 1))

        _status, body = self.act("SW-65000", "restore")
        self.assertIn("SW-65000C", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.counts(), (1, 1))

        status, _body = self.create(walk_id="SW-65000E", walked_by="Omar65000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))

        _status, body = self.act(
            "SW-65000E",
            "correct",
            walk_date="2027-01-08",
            walked_by="Mona65000",
            area="Levels 65000",
            notes="weekly65000",
        )
        self.assertIn("SW-65000C", body)
        self.assertIn("already recorded", body)
        walked_by = self.sql(
            "SELECT walked_by FROM safety_walks WHERE walk_id='SW-65000E'"
        )[0][0]
        self.assertEqual(walked_by, "Omar65000")
        self.assertEqual(self.counts(), (2, 1))

        self.act("SW-65000C", "withdraw")
        self.assertEqual(self.counts(), (1, 2))

        status, _body = self.act("SW-65000", "restore")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))


if __name__ == "__main__":
    unittest.main()
