"""Scaffold overdue / do-not-use stays on Today until a pass.

Hand first, today 2027-01-11:
- SC-2345 erected 2027-01-02, interval 7, pass 2027-01-02
  -> due 2027-01-09, overdue 2 days.
- SC2-2345 erected 2027-01-05, interval 7, fail 2027-01-10
  (missing toe board) -> do not use.
- SC3-2345 erected 2027-01-10, interval 7, pass 2027-01-11
  -> due 2027-01-18, absent from the card.
Pass inspections today clear both named scaffolds.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldMorningWd2345Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2345",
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
                "location": "North elevation",
                "description": "Tube and coupler",
                "erected_date": erected,
                "competent_person": "Dana2345",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def inspect(self, tag_id: str, when: str, result: str, findings: str) -> None:
        self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Dana2345",
                "result": result,
                "findings": findings,
            },
        )

    def test_overdue_and_do_not_use_named_on_today_until_pass(self) -> None:
        self.add("SC-2345", "2027-01-02")
        self.add("SC2-2345", "2027-01-05")
        self.add("SC3-2345", "2027-01-10")
        self.inspect("SC-2345", "2027-01-02", "pass", "Complete")
        self.inspect("SC2-2345", "2027-01-10", "fail", "missing toe board")
        self.inspect("SC3-2345", "2027-01-11", "pass", "Complete")
        body = self.get_ok("/")
        self.assertIn("Scaffolds needing inspection", body)
        self.assertIn("SC-2345", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2 days overdue", body)
        self.assertIn("SC2-2345", body)
        self.assertIn("do not use", body)
        self.assertIn("missing toe board", body)
        self.assertNotIn("SC3-2345", body)
        # Reopening the app keeps both named; only a pass clears.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        body = self.get_ok("/")
        self.assertIn("SC-2345", body)
        self.assertIn("SC2-2345", body)
        self.inspect("SC-2345", "2027-01-11", "pass", "Complete")
        self.inspect("SC2-2345", "2027-01-11", "pass", "Toe board fitted")
        body = self.get_ok("/")
        self.assertNotIn("SC-2345", body)
        self.assertNotIn("SC2-2345", body)


if __name__ == "__main__":
    unittest.main()
