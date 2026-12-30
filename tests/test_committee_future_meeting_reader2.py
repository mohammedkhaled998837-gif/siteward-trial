"""Safety committee meeting dated after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): a
meeting dated 2027-01-12 -- tomorrow, the usual one-day typo --
with a 30-day cadence records a meeting nobody has held yet as
"held" and pushes the next meeting due to 2027-02-11, hiding
that a meeting is due now. It must be refused naming
meeting_date and today, nothing saved. The same meeting dated
today, 2027-01-11, is accepted: next due 2027-01-11 + 30 days
= 2027-02-10.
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
    "meeting_id": "MEET-2027-01",
    "site_id": "1",
    "chair": "Dana Safety",
    "cadence_days": "30",
    "notes": "",
}


class CommitteeFutureMeetingReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Committee Site Reader2",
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

    def test_tomorrow_meeting_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/committee", dict(FORM, meeting_date="2027-01-12")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("meeting_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM committee_meetings")[0][0], 0)

        status, _h, body = self.c.post(
            "/committee", dict(FORM, meeting_date="2027-01-11")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT meeting_date, cadence_days FROM committee_meetings"),
            [("2027-01-11", 30)],
        )
        status, _h, body = self.c.request("GET", "/committee")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-02-10", body)


if __name__ == "__main__":
    unittest.main()
