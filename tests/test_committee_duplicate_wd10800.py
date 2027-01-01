"""Identical live committee meeting under a new id refused.

Hand calculation first (today 2027-01-11): MT-10800 on 2027-01-08,
chair Nadia10800, cadence 30, notes Monthly10800: live meetings 1,
next due 2027-02-07. Resubmitting the identical meeting as
MT-10800B (cadence typed 030) must be refused naming MT-10800 and
live stays 1. A different meeting the same day, chair Omar10800,
is accepted: live 2. After withdrawing MT-10800, re-recording the
identical meeting is accepted because a withdrawn meeting does not
block: live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDuplicateWd10800Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Committee Site10800",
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
            "meeting_id": "MT-10800",
            "site_id": "1",
            "meeting_date": "2027-01-08",
            "chair": "Nadia10800",
            "cadence_days": "30",
            "notes": "Monthly10800",
        }
        fields.update(over)
        status, _h, body = self.c.post("/committee", fields)
        return str(status), str(body)

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM committee_meetings WHERE withdrawn=0")[0][0]
        )

    def test_identical_live_meeting_refused_counts_stand(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)

        status, body = self.create(meeting_id="MT-10800B", cadence_days="030")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("MT-10800", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.create(meeting_id="MT-10800C", chair="Omar10800")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        pk = int(
            self.sql("SELECT id FROM committee_meetings WHERE meeting_id='MT-10800'")[
                0
            ][0]
        )
        self.post_ok(
            f"/committee/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice10800",
                "actor": "Mona10800",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.live(), 1)
        status, _body = self.create(meeting_id="MT-10800D")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
