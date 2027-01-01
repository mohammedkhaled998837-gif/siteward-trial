"""Fall area check due today named on Today until checked.

Hand calculation first (today 2027-01-11, entered interval 7):
- FA-2456 ready 2027-01-04, due 2027-01-11 = due today, not
  overdue, so it must be named on Today.
- FA2-2456 ready 2027-01-05, due 2027-01-12, so absent.
- FA3-2456 ready 2027-01-03, due 2027-01-10 = 1 day overdue,
  named in the overdue card only.
A ready check for FA-2456 on 2027-01-11 clears only it (next
due 2027-01-18); FA3-2456 stays overdue. Reopening keeps both.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallDueTodayWd2456Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "street_address": "9 Dock Rd",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self, area_id: str) -> int:
        conn = sqlite3.connect(self.db)
        rows: list[tuple[Any, ...]] = conn.execute(
            "SELECT id FROM fall_areas WHERE area_id=?", (area_id,)
        ).fetchall()
        conn.close()
        return int(rows[0][0])

    def add(self, area_id: str, location: str, ready_on: str) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": "1",
                "location": location,
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": "7",
                "opened_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(
            f"/fall-board/{self.pk(area_id)}/check",
            {
                "check_id": f"FC-{area_id}",
                "checked_date": ready_on,
                "checked_by": "Dana",
                "result": "ready",
                "findings": "",
            },
        )

    def test_due_today_and_overdue_named_until_checked(self) -> None:
        self.add("FA-2456", "Roof edge north", "2027-01-04")
        self.add("FA2-2456", "Roof edge south", "2027-01-05")
        self.add("FA3-2456", "Roof edge east", "2027-01-03")

        today = self.get_ok("/")
        self.assertIn("Fall-protection checks due today", today)
        self.assertIn("FA-2456", today)
        self.assertIn("Roof edge north", today)
        self.assertIn("check due today 2027-01-11", today)
        self.assertIn("Fall-protection checks overdue", today)
        self.assertIn("FA3-2456", today)
        self.assertIn("1 day overdue", today)
        self.assertNotIn("FA2-2456", today)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/", reopened)
        self.assertIn("FA-2456", today)
        self.assertIn("FA3-2456", today)

        self.post_ok(
            f"/fall-board/{self.pk('FA-2456')}/check",
            {
                "check_id": "FC-2456D",
                "checked_date": "2027-01-11",
                "checked_by": "Dana",
                "result": "ready",
                "findings": "",
            },
        )
        today = self.get_ok("/")
        self.assertNotIn("FA-2456", today)
        self.assertIn("FA3-2456", today)
        self.assertIn("2027-01-18", self.get_ok("/fall-board"))


if __name__ == "__main__":
    unittest.main()
