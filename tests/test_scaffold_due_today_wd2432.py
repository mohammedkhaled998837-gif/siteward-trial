"""Scaffold inspection due today named on Today until inspected.

Hand first, today 2027-01-11, entered interval 7 days:
- SC-2432 pass 2027-01-04 -> due 2027-01-11: due today, named
  on Today, not overdue.
- SC2-2432 pass 2027-01-05 -> due 2027-01-12: absent.
- SC3-2432 pass 2027-01-03 -> due 2027-01-10: 1 day overdue.
Reopening keeps SC-2432 named; a pass on 2027-01-11 moves its
due date to 2027-01-18 and clears only it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldDueTodayWd2432Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2432",
                "opened_date": "2026-12-01",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self, tag_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def add(self, tag_id: str, erected: str) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": "1",
                "location": "North elevation2432",
                "description": "Tube and coupler",
                "erected_date": erected,
                "competent_person": "Dana2432",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def inspect(self, tag_id: str, when: str) -> None:
        self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Dana2432",
                "result": "pass",
                "findings": "Complete",
            },
        )

    def test_due_today_named_on_today_until_inspected(self) -> None:
        self.add("SC-2432", "2027-01-04")
        self.add("SC2-2432", "2027-01-05")
        self.add("SC3-2432", "2027-01-03")
        self.inspect("SC-2432", "2027-01-04")
        self.inspect("SC2-2432", "2027-01-05")
        self.inspect("SC3-2432", "2027-01-03")
        body = self.get_ok("/")
        self.assertIn("Scaffolds needing inspection", body)
        self.assertIn("SC-2432", body)
        self.assertIn("inspection due today", body)
        self.assertIn("2027-01-11", body)
        self.assertNotIn("SC2-2432", body)
        self.assertIn("SC3-2432", body)
        self.assertIn("1 day overdue", body)
        # Reopening the app keeps the due-today scaffold named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        body = self.get_ok("/")
        self.assertIn("SC-2432", body)
        self.assertIn("inspection due today", body)
        # Today's pass clears only SC-2432; the overdue one stays.
        self.inspect("SC-2432", "2027-01-11")
        body = self.get_ok("/")
        self.assertNotIn("SC-2432", body)
        self.assertIn("SC3-2432", body)


if __name__ == "__main__":
    unittest.main()
