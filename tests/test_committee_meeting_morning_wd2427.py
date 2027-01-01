"""Overdue safety committee meeting named on Today.

Hand expectation, written before running. Today 2027-01-11.
- Alpha Yard2427 meeting SC-2427A held 2026-12-08 with entered
  cadence 30 days: next meeting due 2027-01-07, 4 days overdue,
  named on Today; reopening keeps it.
- Earlier Alpha meeting SC-2427OLD (2026-11-08, cadence 30) was
  followed by SC-2427A, so it is not named again.
- Beta Yard2427 meeting SC-2427B held 2027-01-05, cadence 30,
  next due 2027-02-04: absent.
Recording the Alpha meeting held 2027-01-11 clears only Alpha.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeMeetingMorningWd2427Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        for name in ("Alpha Yard2427", "Beta Yard2427"):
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
        # Sites with no emergency card, and cards with no live
        # contact, are named on Today (ea61a17a, 596b775f); give
        # both sites a verified card with a contact, due
        # 2027-02-04, so only the meeting naming is under test.
        for site_id in ("1", "2"):
            self.post_ok(
                "/emergency-card",
                {
                    "card_id": f"EC-2427-{site_id}",
                    "site_id": site_id,
                    "assembly_point": "Gate2427",
                    "reporting_means": "radio",
                    "verified_date": "2027-01-05",
                    "verified_by": "Dina2427",
                    "review_interval_days": "30",
                    "notes": "",
                },
            )
            self.post_ok(
                f"/emergency-card/{site_id}",
                {
                    "form": "add_contact",
                    "contact_id": f"CT-2427-{site_id}",
                    "person_name": "Dina2427",
                    "role": "warden",
                    "phone": "0100",
                    "duty_note": "",
                },
            )
        self.meeting("SC-2427OLD", "1", "2026-11-08", "Dina2427")
        self.meeting("SC-2427A", "1", "2026-12-08", "Dina2427")
        self.meeting("SC-2427B", "2", "2027-01-05", "Mona2427")

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))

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

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_overdue_meeting_on_today_until_held(self):
        body = self.today()
        self.assertIn("Committee meeting overdue", body)
        self.assertIn("SC-2427A", body)
        self.assertIn("Alpha Yard2427", body)
        self.assertIn("Dina2427", body)
        self.assertIn("2027-01-07", body)
        self.assertIn("4 days overdue", body)
        self.assertNotIn("SC-2427OLD", body)
        self.assertNotIn("SC-2427B", body)
        self.assertNotIn("Beta Yard2427", body)

        body = self.today(self.client())
        self.assertIn("SC-2427A", body)
        self.assertIn("4 days overdue", body)

        self.meeting("SC-2427C", "1", "2027-01-11", "Dina2427")
        body = self.today()
        self.assertNotIn("SC-2427A", body)
        self.assertNotIn("SC-2427B", body)


if __name__ == "__main__":
    unittest.main()
