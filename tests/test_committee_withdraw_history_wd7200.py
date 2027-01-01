"""Committee withdraw and restore stay in correction history.

Hand calculation before running (today 2027-01-11): meeting
SC-7200 held 2027-01-05, chair Dina7200, cadence 30 days, so
next due 2027-02-04. Attendees Sara7200 and Omar7200 present,
Mona7200 absent: present 2, absent 1. One decision "Refit
guard7200", owner Omar7200, due 2027-01-20. Withdrawn
2027-01-10 by Dana7200 ("entered twice7200"), restored
2027-01-11 by Dana7200 ("it was the only meeting7200"). After
restore the meeting stands held, present 2 / absent 1, next
due 2027-02-04, decision unchanged, and both events stay
named with reason, actor and date on the screen and in the
CSV correction_note.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeWithdrawHistoryWd7200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha7200','2027-01-01')"
        )
        conn.commit()
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def test_withdraw_and_restore_stay_named(self) -> None:
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-7200",
                "site_id": "1",
                "meeting_date": "2027-01-05",
                "chair": "Dina7200",
                "cadence_days": "30",
                "notes": "January committee7200",
            },
        )
        for name, present in (
            ("Sara7200", "present"),
            ("Omar7200", "present"),
            ("Mona7200", "absent"),
        ):
            self.post_ok(
                "/committee/1",
                {"form": "attendee", "name": name, "role": "rep", "present": present},
            )
        self.post_ok(
            "/committee/1",
            {
                "form": "decision",
                "decision": "Refit guard7200",
                "owner": "Omar7200",
                "due_date": "2027-01-20",
            },
        )
        _s, _h, body = self.c.request("GET", "/committee/1")
        self.assertIn("present 2", body)
        self.assertIn("absent 1", body)
        self.assertIn("2027-02-04", body)

        self.post_ok(
            "/committee/1",
            {
                "form": "withdraw",
                "reason": "entered twice7200",
                "actor": "Dana7200",
                "event_date": "2027-01-10",
            },
        )
        _s, _h, body = self.c.request("GET", "/committee/1")
        self.assertIn("withdrawn", body)
        self.assertIn("entered twice7200", body)

        self.post_ok(
            "/committee/1",
            {
                "form": "restore",
                "reason": "it was the only meeting7200",
                "actor": "Dana7200",
                "event_date": "2027-01-11",
            },
        )
        _s, _h, body = self.c.request("GET", "/committee/1")
        self.assertIn("held", body)
        self.assertIn("present 2", body)
        self.assertIn("absent 1", body)
        self.assertIn("2027-02-04", body)
        self.assertIn("Refit guard7200", body)
        # Both events stay named after restore.
        self.assertIn("entered twice7200", body)
        self.assertIn("it was the only meeting7200", body)
        self.assertIn("Dana7200", body)

        _s, _h, body = self.c.request("GET", "/committee/1.csv")
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1, body)
        self.assertEqual(rows[0]["status"], "held")
        self.assertEqual(rows[0]["present"], "2")
        self.assertEqual(rows[0]["absent"], "1")
        self.assertEqual(rows[0]["next_meeting_due"], "2027-02-04")
        self.assertIn("entered twice7200", rows[0]["correction_note"])
        self.assertIn("it was the only meeting7200", rows[0]["correction_note"])
        self.assertIn("Dana7200", rows[0]["correction_note"])


if __name__ == "__main__":
    unittest.main()
