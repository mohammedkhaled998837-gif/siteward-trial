"""Correcting a walk date before its site opened is refused.

Hand expectation, today 2027-01-20: Alpha opened 2027-01-05 and
the walk was held 2027-01-10. Recording a walk dated 2027-01-04,
the day before opening, is already refused; correcting the
standing walk's date to 2027-01-04 must be refused the same way,
naming both dates, and the stored date stays 2027-01-10.
Correcting to the opening day 2027-01-05 still records.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkDateBeforeOpeningReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 20)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha reader1",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/safety-walk",
            {
                "walk_id": "SW-1",
                "site_id": "1",
                "walk_date": "2027-01-10",
                "walked_by": "Manager",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def walk_dates(self) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT walk_date FROM safety_walks").fetchall()
        conn.close()
        return rows

    def correct(self, walk_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/safety-walk/1",
            {
                "form": "correct",
                "walk_date": walk_date,
                "walked_by": "Manager",
                "area": "Levels 1-2",
                "notes": "",
                "reason": "date typed wrong",
                "actor": "Manager",
                "event_date": "2027-01-20",
            },
        )
        return status, str(body)

    def test_correct_walk_before_opening_refused(self) -> None:
        status, body = self.correct("2027-01-04")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2027-01-04", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(self.walk_dates(), [("2027-01-10",)])
        status, body = self.correct("2027-01-05")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.walk_dates(), [("2027-01-05",)])


if __name__ == "__main__":
    unittest.main()
