"""Correcting a hazard report past its action's due date is refused.

Hand expectation first (today 2027-01-11): report HZ-0850G6
reported 2027-01-06, converted 2027-01-11 to an action due
2027-01-07 (due >= reported, so it stands; open 1, overdue 1,
created 2027-01-11). Correcting reported_date to 2027-01-08
would leave the action due before the report that raised it, so
it is refused naming the report, the due date and the new
reported date; reported_date stays 2027-01-06. Correcting to
2027-01-07, the due day itself, still records.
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
    "report_id": "HZ-0850G6",
    "kind": "hazard",
    "site_id": "1",
    "reported_date": "2027-01-06",
    "reporter": "Mona0850G6",
    "location": "Bay 0850G6",
    "description": "Guard rail missing 0850G6",
    "immediate_action": "Area cordoned 0850G6",
}


class HazardEditStrandsActionDueWatchdog0850G6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 11)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha0850G6",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        status, _h, body = self.c.post("/hazards", FORM)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/hazards/1/convert",
            {
                "title": "Fit guard rail 0850G6",
                "owner": "Omar0850G6",
                "due_date": "2027-01-07",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_reported_date_cannot_pass_its_action_due_date(self) -> None:
        self.assertEqual(
            self.sql("SELECT created_date, due_date, status FROM actions"),
            [("2027-01-11", "2027-01-07", "open")],
        )
        status, _h, body = self.c.post(
            "/hazards/1/edit",
            dict(FORM, reported_date="2027-01-08", reason="date corrected"),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("HZ-0850G6", body)
        self.assertIn("2027-01-07", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT reported_date FROM hazard_reports"),
            [("2027-01-06",)],
        )
        self.assertEqual(
            self.sql("SELECT due_date FROM actions"),
            [("2027-01-07",)],
        )

        status, _h, body = self.c.post(
            "/hazards/1/edit",
            dict(FORM, reported_date="2027-01-07", reason="date corrected"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT reported_date FROM hazard_reports"),
            [("2027-01-07",)],
        )


if __name__ == "__main__":
    unittest.main()
