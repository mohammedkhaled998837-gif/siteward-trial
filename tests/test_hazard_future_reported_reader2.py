"""Hazard report dated after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): a near
miss reported 2027-01-12 -- tomorrow, the usual one-day typo --
records a report nobody has made yet and ages it -1 day instead
of 0. It must be refused naming reported_date and today, nothing
saved. The same report dated today, 2027-01-11, is accepted and
stored once.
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
    "report_id": "NM-2027-01",
    "kind": "near_miss",
    "site_id": "1",
    "reporter": "Dana Safety",
    "location": "Bay 3",
    "description": "Load shifted on the forks",
    "immediate_action": "Area cordoned",
}


class HazardFutureReportedReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Hazard Site Reader2",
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

    def test_tomorrow_report_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/hazards", dict(FORM, reported_date="2027-01-12")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("reported_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hazard_reports")[0][0], 0)

        status, _h, body = self.c.post(
            "/hazards", dict(FORM, reported_date="2027-01-11")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT report_id, reported_date FROM hazard_reports"),
            [("NM-2027-01", "2027-01-11")],
        )


if __name__ == "__main__":
    unittest.main()
