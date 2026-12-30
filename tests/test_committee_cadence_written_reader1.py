"""Committee cadence written digits (reader round 12).

Hand expectation: cadence is whole days of at least 1.
- 5000 zeros before 30 is the number 30: meeting 2027-01-05
  records with cadence_days 30.
- Arabic-Indic zero is zero: refused by name, nothing saved.
- Superscript two is not a decimal number: refused by name,
  nothing saved (not a 500 page).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeCadenceWrittenTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Cadence Site",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_meeting(self, meeting_id: str, cadence: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina",
                "cadence_days": cadence,
                "notes": "",
            },
        )
        return status, str(body)

    def cadences(self) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT meeting_id, cadence_days FROM committee_meetings ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_written_cadence_read_or_refused_by_name(self) -> None:
        status, body = self.post_meeting("SC-PAD", "0" * 5000 + "30")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        for meeting_id, cadence in (("SC-ZERO", "٠"), ("SC-SUPER", "²")):
            status, body = self.post_meeting(meeting_id, cadence)
            self.assertIn("not a whole number of days of at least 1", body)
            self.assertFalse(status.startswith("500"), status)
        status, body = self.post_meeting("SC-HUGE", "9" * 5000)
        self.assertIn("past any date that can be shown", body)
        self.assertFalse(status.startswith("500"), status)
        self.assertEqual(self.cadences(), [("SC-PAD", 30)])


if __name__ == "__main__":
    unittest.main()
