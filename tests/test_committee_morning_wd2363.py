"""QUEUE job27: overdue committee decision named on Today.

Hand expectation, written before running. Today 2027-01-11.
Meeting SC-2363 at Alpha Yard, 2027-01-05.
- "Refit guard2363", owner Omar2363, due 2027-01-08, not yet
  converted to an action: 3 days overdue, named on Today with
  owner, site, meeting, due date and 3 days; reopening keeps it.
- "Paint lines2363", owner Lina2363, due 2027-01-09, unconverted:
  2 days overdue, named the same way.
- "Order gloves2363", owner Omar2363, due 2027-01-20: not due,
  absent.
Converting Refit guard2363 to an action and closing it with
evidence and a verifier clears only that decision; Paint
lines2363 stays named, 2 days overdue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeMorningWd2363Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-2363",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina2363",
                "cadence_days": "30",
                "notes": "January committee",
            },
        )
        self.pk = self.sql("SELECT id FROM committee_meetings")[0][0]
        self.decisions = {}
        for text, owner, due in (
            ("Refit guard2363", "Omar2363", "2027-01-08"),
            ("Paint lines2363", "Lina2363", "2027-01-09"),
            ("Order gloves2363", "Omar2363", "2027-01-20"),
        ):
            self.post_ok(
                f"/committee/{self.pk}",
                {"form": "decision", "decision": text, "owner": owner, "due_date": due},
            )
            self.decisions[text] = self.sql(
                "SELECT id FROM committee_decisions WHERE decision=?", (text,)
            )[0][0]

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_overdue_decisions_on_today_until_completed(self):
        body = self.today()
        self.assertIn("Refit guard2363", body)
        self.assertIn("Omar2363", body)
        self.assertIn("Paint lines2363", body)
        self.assertIn("Lina2363", body)
        self.assertIn("Alpha Yard", body)
        self.assertIn("SC-2363", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("3 days overdue", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2 days overdue", body)
        self.assertNotIn("Order gloves2363", body)

        body = self.today(self.client())
        self.assertIn("Refit guard2363", body)
        self.assertIn("Paint lines2363", body)

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(self.decisions["Refit guard2363"]),
                "title": "Refit guard2363",
                "owner": "Omar2363",
                "due_date": "2027-01-08",
            },
        )
        action_id = self.sql(
            "SELECT action_id FROM committee_decisions WHERE id=?",
            (self.decisions["Refit guard2363"],),
        )[0][0]
        self.post_ok(
            f"/actions/{action_id}",
            {
                "form": "close",
                "evidence_note": "guard refitted, photo filed",
                "verified_by": "Dina2363",
            },
        )
        body = self.today()
        self.assertNotIn("Refit guard2363", body)
        self.assertIn("Paint lines2363", body)
        self.assertIn("2 days overdue", body)
        self.assertNotIn("Order gloves2363", body)


if __name__ == "__main__":
    unittest.main()
