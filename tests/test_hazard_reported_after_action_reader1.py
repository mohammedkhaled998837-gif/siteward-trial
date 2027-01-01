"""Correcting a hazard report past its corrective action is refused.

Hand expectation first: report HZ-1 reported 2027-01-10, converted
2027-01-15 to an action due 2027-01-20. At month close
(2027-01-31) correcting the reported date to 2027-01-25 would put
the report after the action it created (created 2027-01-15, due
2027-01-20): refused naming the report, the action and both
dates, reported date stays 2027-01-10. Correcting to the action's
creation day, 2027-01-15, still records.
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
    "report_id": "HZ-1",
    "kind": "hazard",
    "site_id": "1",
    "reported_date": "2027-01-10",
    "reporter": "Dana Safety",
    "location": "Bay 3",
    "description": "Guard rail missing",
    "immediate_action": "Area cordoned",
}


class HazardReportedAfterActionReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 15)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Hazard Site Reader1",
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
        status, _h, body = self.c.post("/hazards", FORM)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/hazards/1/convert",
            {"title": "Fit guard rail", "owner": "Sam", "due_date": "2027-01-20"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.today = date(2027, 1, 31)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_reported_date_cannot_pass_its_action(self) -> None:
        self.assertEqual(
            self.sql("SELECT created_date, due_date FROM actions"),
            [("2027-01-15", "2027-01-20")],
        )
        status, _h, body = self.c.post(
            "/hazards/1/edit",
            dict(FORM, reported_date="2027-01-25", reason="date corrected"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("HZ-1", body)
        self.assertIn("2027-01-25", body)
        self.assertIn("2027-01-15", body)
        self.assertEqual(
            self.sql("SELECT reported_date FROM hazard_reports"),
            [("2027-01-10",)],
        )

        status, _h, body = self.c.post(
            "/hazards/1/edit",
            dict(FORM, reported_date="2027-01-15", reason="date corrected"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT reported_date FROM hazard_reports"),
            [("2027-01-15",)],
        )


if __name__ == "__main__":
    unittest.main()
