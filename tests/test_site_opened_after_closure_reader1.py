"""Correcting a closed site's opening past its closure (real-day).

Hand expectation, today 2027-02-01: Alpha opened 2027-01-05 and
closed 2027-01-31. Correcting the opening date to 2027-02-01 would
leave the site closed the day before it opened, so it is refused
naming both dates and the opening stays 2027-01-05. Correcting to
2027-01-31 (the closure day) records.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
    "name": "Alpha",
    "street_address": "1 Rd",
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
}


class SiteOpenedAfterClosureReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 1)))
        status, _h, body = self.c.post("/sites", SITE)
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-31", "closure_reason": "finished"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_opened_after_closure_refused(self) -> None:
        _status, _h, body = self.c.post(
            "/sites/1", {**SITE, "opened_date": "2027-02-01"}
        )
        self.assertIn("2027-02-01", str(body))
        self.assertIn("2027-01-31", str(body))
        self.assertEqual(
            self.sql("SELECT opened_date, closed_date FROM sites WHERE id=1"),
            [("2027-01-05", "2027-01-31")],
        )

        status, _h, body = self.c.post(
            "/sites/1", {**SITE, "opened_date": "2027-01-31"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.assertEqual(
            self.sql("SELECT opened_date, closed_date FROM sites WHERE id=1"),
            [("2027-01-31", "2027-01-31")],
        )
