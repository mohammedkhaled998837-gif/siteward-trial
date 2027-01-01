"""Near-miss corrective action overdue named on Today.

Hand expectation, written before running. Today 2027-01-11.
- NM-2354 reported 2027-01-05, converted to an action due
  2027-01-08: 3 days overdue, named on Today with its source.
- NM-2355 reported 2027-01-06, action due 2027-01-09:
  2 days overdue, also named.
Reopening keeps both; closing the first clears only it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class NearMissActionMorningWd2354Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        conn = store.connect(self.db)
        conn.execute(
            "INSERT INTO sites(name, opened_date) VALUES('Alpha Yard', '2026-11-02')"
        )
        conn.commit()
        conn.close()
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def near_miss_action(self, code, reported, title, due):
        self.post_ok(
            "/hazards",
            {
                "report_id": code,
                "kind": "near_miss",
                "site_id": "1",
                "reported_date": reported,
                "reporter": "Sara2354",
                "location": "Bay 3",
                "description": f"Load swung {code}",
                "immediate_action": "Area taped off",
            },
        )
        hid = self.sql("SELECT id FROM hazard_reports WHERE report_id=?", (code,))[0][0]
        self.post_ok(
            f"/hazards/{hid}/convert",
            {"title": title, "owner": "Nadia2354", "due_date": due},
        )
        return self.sql("SELECT action_id FROM hazard_reports WHERE id=?", (hid,))[0][0]

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_overdue_near_miss_actions_named_until_closed(self):
        first = self.near_miss_action(
            "NM-2354", "2027-01-05", "Re-rig lift plan 2354", "2027-01-08"
        )
        self.near_miss_action(
            "NM-2355", "2027-01-06", "Spotter roster 2355", "2027-01-09"
        )

        body = self.today()
        self.assertIn("Overdue corrective actions", body)
        self.assertIn("Re-rig lift plan 2354", body)
        self.assertIn("Near miss NM-2354", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("3 days overdue", body)
        self.assertIn("Spotter roster 2355", body)
        self.assertIn("Near miss NM-2355", body)
        self.assertIn("2 days overdue", body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("3 days overdue", self.today())

        self.post_ok(
            f"/actions/{first}",
            {
                "form": "close",
                "evidence_note": "New lift plan signed 2354",
                "verified_by": "Omar2354",
            },
        )
        body = self.today()
        self.assertNotIn("Re-rig lift plan 2354", body)
        self.assertIn("Spotter roster 2355", body)
        self.assertIn("2 days overdue", body)


if __name__ == "__main__":
    unittest.main()
