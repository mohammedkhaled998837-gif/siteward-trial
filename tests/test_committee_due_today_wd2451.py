"""Committee decision due today named on Today.

Hand expectation, written before running. Today 2027-01-11.
Meeting SC-2451 at Alpha Yard, 2027-01-05.
- "Refit guard2451", owner Omar2451, due 2027-01-11, not yet
  converted to an action: due today, not overdue, named on
  Today with owner, site, meeting and due date; reopening
  keeps it.
- "Order gloves2451", owner Omar2451, due 2027-01-12: not due
  yet, absent.
- "Paint lines2451", owner Lina2451, due 2027-01-10,
  unconverted: 1 day overdue, named in the overdue card only.
Converting Refit guard2451 to an action and closing it with
evidence and a verifier clears only that decision; Paint
lines2451 stays named, 1 day overdue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeDueTodayWd2451Tests(unittest.TestCase):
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
                "meeting_id": "SC-2451",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina2451",
                "cadence_days": "30",
                "notes": "January committee",
            },
        )
        self.pk = self.sql("SELECT id FROM committee_meetings")[0][0]
        self.decisions = {}
        for text, owner, due in (
            ("Refit guard2451", "Omar2451", "2027-01-11"),
            ("Order gloves2451", "Omar2451", "2027-01-12"),
            ("Paint lines2451", "Lina2451", "2027-01-10"),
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

    def test_decision_due_today_on_today_until_completed(self):
        body = self.today()
        self.assertIn("Committee decisions due today", body)
        self.assertIn("Refit guard2451", body)
        self.assertIn("Omar2451", body)
        self.assertIn("Alpha Yard", body)
        self.assertIn("SC-2451", body)
        self.assertIn("2027-01-11", body)
        self.assertIn("due today", body)
        self.assertNotIn("Order gloves2451", body)
        self.assertIn("Paint lines2451", body)
        self.assertIn("1 day overdue", body)

        body = self.today(self.client())
        self.assertIn("Refit guard2451", body)
        self.assertIn("Paint lines2451", body)

        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "convert",
                "decision_id": str(self.decisions["Refit guard2451"]),
                "title": "Refit guard2451",
                "owner": "Omar2451",
                "due_date": "2027-01-11",
            },
        )
        action_id = self.sql(
            "SELECT action_id FROM committee_decisions WHERE id=?",
            (self.decisions["Refit guard2451"],),
        )[0][0]
        self.post_ok(
            f"/actions/{action_id}",
            {
                "form": "close",
                "evidence_note": "guard refitted, photo filed",
                "verified_by": "Dina2451",
            },
        )
        body = self.today()
        self.assertNotIn("Refit guard2451", body)
        self.assertIn("Paint lines2451", body)
        self.assertIn("1 day overdue", body)
        self.assertNotIn("Order gloves2451", body)


if __name__ == "__main__":
    unittest.main()
