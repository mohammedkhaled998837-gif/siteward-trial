"""Scaffold withdraw/restore history is kept, not erased.

Hand calculation first (today 2027-01-11): SC-7700 erected
2027-01-04, interval 7 days entered, pass inspection 2027-01-10,
so the next inspection is due 2027-01-17 and the scaffold is in
service; live tags 1. Withdrawing it (reason "entered
twice7700", Mona7700, 2027-01-11) takes it out of the live tags;
restoring it (reason "tag confirmed7700", Omar7700) brings it
back in service with the due date standing. Both events stay
named with reason and actor on the detail screen and in the
correction_note of both CSV exports; a restored scaffold does
not read as if it was never withdrawn.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldWithdrawHistoryWd7700Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Scaffold Site7700",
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
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-7700",
                "site_id": "1",
                "location": "North deck7700",
                "description": "Tube and coupler7700",
                "erected_date": "2027-01-04",
                "competent_person": "Mona7700",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM scaffolds WHERE tag_id='SC-7700'")[0][0])
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-10",
                "competent_person": "Mona7700",
                "result": "pass",
                "findings": "Complete7700",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_withdraw_and_restore_stay_named(self) -> None:
        board = self.get_ok("/scaffold-tags")
        self.assertIn("Live tags: 1", board)
        self.assertIn("2027-01-17", board)

        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "withdraw",
                "reason": "entered twice7700",
                "actor": "Mona7700",
                "event_date": "2027-01-11",
            },
        )
        board = self.get_ok("/scaffold-tags")
        self.assertIn("Live tags: 0", board)
        self.assertIn("entered twice7700", board)

        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "restore",
                "reason": "tag confirmed7700",
                "actor": "Omar7700",
                "event_date": "2027-01-11",
            },
        )
        board = self.get_ok("/scaffold-tags")
        self.assertIn("Live tags: 1", board)
        self.assertIn("in service: 1", board)
        self.assertIn("2027-01-17", board)

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("entered twice7700", detail)
        self.assertIn("Mona7700", detail)
        self.assertIn("tag confirmed7700", detail)
        self.assertIn("Omar7700", detail)

        for path in ("/scaffolds.csv", "/scaffold-tags.csv"):
            rows = list(csv.DictReader(io.StringIO(self.get_ok(path))))
            self.assertEqual(len(rows), 1, path)
            row = rows[0]
            self.assertEqual(row["tag_id"], "SC-7700", path)
            self.assertEqual(row["status"], "in service", path)
            self.assertEqual(row["next_inspection_due"], "2027-01-17", path)
            self.assertIn("entered twice7700", row["correction_note"], path)
            self.assertIn("Mona7700", row["correction_note"], path)
            self.assertIn("tag confirmed7700", row["correction_note"], path)
            self.assertIn("Omar7700", row["correction_note"], path)


if __name__ == "__main__":
    unittest.main()
