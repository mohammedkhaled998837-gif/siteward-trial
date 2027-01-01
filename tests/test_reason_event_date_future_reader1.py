"""Correct/withdraw/restore event dates typed tomorrow (real-day).

Hand expectation (today 2027-03-10): withdrawing a fall area
with event_date 2027-03-11, the usual one-day typo, is refused
naming the date and today and the area stays live; withdrawing
dated today records. Restoring dated 2027-03-11 is refused the
same way and the area stays withdrawn; restoring dated today
records. The shared reason/actor/event-date check is the one
place every correct/withdraw/restore screen reads.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ReasonEventDateFutureReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-02-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FB-1",
                "site_id": "1",
                "location": "Roof edge",
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": "7",
                "opened_date": "2027-03-01",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM fall_areas")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def act(self, form: str, event_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/fall-board/{self.pk}",
            {
                "form": form,
                "reason": "work finished",
                "actor": "Dana",
                "event_date": event_date,
            },
        )
        return str(status), str(body)

    def test_tomorrow_withdraw_restore_refused(self) -> None:
        status, body = self.act("withdraw", "2027-03-11")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-03-11", body)
        self.assertIn("2027-03-10", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM fall_areas"), [(0,)])

        status, _body = self.act("withdraw", "2027-03-10")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT withdrawn FROM fall_areas"), [(1,)])

        status, body = self.act("restore", "2027-03-11")
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-03-11", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM fall_areas"), [(1,)])

        status, _body = self.act("restore", "2027-03-10")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT withdrawn FROM fall_areas"), [(0,)])


if __name__ == "__main__":
    unittest.main()
