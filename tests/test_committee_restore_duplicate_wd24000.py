"""Restoring or chair-correcting into an identical live meeting refused.

Hand calculation first (today 2027-01-11): MT-24000 on 2027-01-08,
chair Nadia24000, cadence 30, notes Monthly24000: live 1, next due
2027-02-07. Withdraw it and re-record identical as MT-24000D: live 1,
withdrawn 1. Restoring MT-24000 must be refused naming MT-24000D and
live stays 1. A different meeting the same day, chair Omar24000, is
accepted: live 2. Correcting its chair to Nadia24000 would make it
identical to MT-24000D, so it is refused naming MT-24000D and the
chair stays Omar24000; correcting to Layla24000 stands, live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeRestoreDuplicateWd24000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Committee Site24000",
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
            "meeting_id": "MT-24000",
            "site_id": "1",
            "meeting_date": "2027-01-08",
            "chair": "Nadia24000",
            "cadence_days": "30",
            "notes": "Monthly24000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/committee", fields)
        return str(status), str(body)

    def pk(self, meeting_id: str) -> int:
        return int(
            self.sql(
                f"SELECT id FROM committee_meetings WHERE meeting_id='{meeting_id}'"
            )[0][0]
        )

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM committee_meetings WHERE withdrawn=0")[0][0]
        )

    def test_restore_and_chair_correction_cannot_duplicate_live(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        self.post_ok(
            f"/committee/{self.pk('MT-24000')}",
            {
                "form": "withdraw",
                "reason": "entered twice24000",
                "actor": "Mona24000",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(), 0)
        status, _body = self.create(meeting_id="MT-24000D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, _h, body = self.c.post(
            f"/committee/{self.pk('MT-24000')}",
            {
                "form": "restore",
                "reason": "sheet confirmed24000",
                "actor": "Omar24000",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("MT-24000D", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(meeting_id="MT-24000C", chair="Omar24000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        status, _h, body = self.c.post(
            f"/committee/{self.pk('MT-24000C')}",
            {
                "form": "correct_chair",
                "chair": "Nadia24000",
                "reason": "chair was Nadia24000",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("MT-24000D", body)
        self.assertEqual(
            self.sql(
                "SELECT chair FROM committee_meetings WHERE meeting_id='MT-24000C'"
            )[0][0],
            "Omar24000",
        )
        self.assertEqual(self.live(), 2)

        self.post_ok(
            f"/committee/{self.pk('MT-24000C')}",
            {
                "form": "correct_chair",
                "chair": "Layla24000",
                "reason": "chair was Layla24000",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT chair FROM committee_meetings WHERE meeting_id='MT-24000C'"
            )[0][0],
            "Layla24000",
        )
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
