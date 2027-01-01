"""Committee meeting due today named on Today until held.

Hand expectation, written before running. Today 2027-01-11.
- Alpha Yard2446 meeting SC-2446A held 2026-12-12, entered
  cadence 30 days: next due 2027-01-11, due today, named.
- Beta Yard2446 meeting SC-2446B held 2026-12-13, cadence 30:
  next due 2027-01-12, absent.
- Gamma Yard2446 meeting SC-2446C held 2026-12-11, cadence 30:
  next due 2027-01-10, 1 day overdue, in the overdue card only.
Reopening keeps Alpha named; recording Alpha held 2027-01-11
clears only Alpha, Gamma stays overdue.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeMeetingDueTodayWd2446Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        for name in ("Alpha Yard2446", "Beta Yard2446", "Gamma Yard2446"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-11-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.meeting("SC-2446A", "1", "2026-12-12", "Dina2446")
        self.meeting("SC-2446B", "2", "2026-12-13", "Mona2446")
        self.meeting("SC-2446C", "3", "2026-12-11", "Sara2446")

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def meeting(self, meeting_id, site_id, meeting_date, chair):
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": site_id,
                "meeting_date": meeting_date,
                "chair": chair,
                "cadence_days": "30",
                "notes": "committee",
            },
        )

    def card(self, title, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find(title)
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def test_due_today_meeting_on_today_until_held(self):
        due = self.card("Committee meeting due today")
        for text in ("SC-2446A", "Alpha Yard2446", "Dina2446", "2027-01-11"):
            self.assertIn(text, due)
        self.assertNotIn("SC-2446B", due)
        self.assertNotIn("SC-2446C", due)
        overdue = self.card("Committee meeting overdue")
        self.assertIn("SC-2446C", overdue)
        self.assertIn("1 day overdue", overdue)
        self.assertNotIn("SC-2446A", overdue)

        due = self.card("Committee meeting due today", self.client())
        self.assertIn("SC-2446A", due)

        self.meeting("SC-2446D", "1", "2027-01-11", "Dina2446")
        due = self.card("Committee meeting due today")
        self.assertNotIn("SC-2446A", due)
        overdue = self.card("Committee meeting overdue")
        self.assertIn("SC-2446C", overdue)


if __name__ == "__main__":
    unittest.main()
