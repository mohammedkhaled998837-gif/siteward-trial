"""300A certification dated after today is refused by name.

Hand expectation first (today 2027-01-11, closing the 2026
year): average 77 employees, 123456 hours worked. Certifying
with certified_date 2027-01-12 -- tomorrow, the usual one-day
typo at year closing -- records a signature that has not
happened yet, so it must be refused naming certified_date and
today, nothing saved, even though the manager chose a 366-day
future-date horizon in Settings (that horizon is for planned
dates, not a signature). Certifying dated today, 2027-01-11,
is accepted and stored as written.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

FORM = {
    "annual_average_employees": "77",
    "total_hours_worked": "123456",
    "certified_by": "Dana Executive",
    "certified_title": "President",
    "certified_phone": "512-555-0100",
}


class CertifiedFutureReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Certification Site Reader2",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_certification_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/forms/300a?site=1&year=2026",
            dict(FORM, certified_date="2027-01-12"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("certified_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM annual_summaries")[0][0], 0)

        status, _h, body = self.c.post(
            "/forms/300a?site=1&year=2026",
            dict(FORM, certified_date="2027-01-11"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT annual_average_employees, total_hours_worked, "
                "certified_by, certified_date FROM annual_summaries"
            ),
            [("77", "123456", "Dana Executive", "2027-01-11")],
        )


if __name__ == "__main__":
    unittest.main()
