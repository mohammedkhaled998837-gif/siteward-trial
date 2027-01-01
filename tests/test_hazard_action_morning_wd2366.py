"""Hazard converted to overdue action named on Today.

Hand expectation, written before running. Today 2027-01-11.
- HZ-2366 reported 2027-01-04, converted to action
  "Guard trench edge 2366" owner Nadia2366 due 2027-01-08:
  11-8 = 3 days overdue, named on Today with hazard source,
  reported date, owner and due date.
- HZ-2367 reported 2027-01-06, action due 2027-01-10:
  1 day overdue, also named.
Reopening keeps both; closing the first clears only it.
Hazard page keeps reported date exact.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardActionMorningWd2366Tests(unittest.TestCase):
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

    def hazard_action(self, code, reported, title, due):
        self.post_ok(
            "/hazards",
            {
                "report_id": code,
                "kind": "hazard",
                "site_id": "1",
                "reported_date": reported,
                "reporter": "Sara2366",
                "location": "Trench 6",
                "description": f"Unguarded edge {code}",
                "immediate_action": "Area taped off",
            },
        )
        hid = self.sql("SELECT id FROM hazard_reports WHERE report_id=?", (code,))[0][0]
        self.post_ok(
            f"/hazards/{hid}/convert",
            {"title": title, "owner": "Nadia2366", "due_date": due},
        )
        action = self.sql("SELECT action_id FROM hazard_reports WHERE id=?", (hid,))[0][
            0
        ]
        return hid, action

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_overdue_hazard_actions_named_until_closed(self):
        first_hazard, first = self.hazard_action(
            "HZ-2366", "2027-01-04", "Guard trench edge 2366", "2027-01-08"
        )
        self.hazard_action(
            "HZ-2367", "2027-01-06", "Cover trench crossing 2367", "2027-01-10"
        )

        body = self.today()
        self.assertIn("Overdue corrective actions", body)
        self.assertIn("Guard trench edge 2366", body)
        self.assertIn("Hazard HZ-2366", body)
        self.assertIn("reported 2027-01-04", body)
        self.assertIn("Nadia2366", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("3 days overdue", body)
        self.assertIn("Cover trench crossing 2367", body)
        self.assertIn("Hazard HZ-2367", body)
        self.assertIn("reported 2027-01-06", body)
        self.assertIn("1 day overdue", body)

        status, _h, hazard_body = self.c.request("GET", f"/hazards/{first_hazard}")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-01-04", hazard_body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("3 days overdue", self.today())

        self.post_ok(
            f"/actions/{first}",
            {
                "form": "close",
                "evidence_note": "Guard rail fitted 2366",
                "verified_by": "Omar2366",
            },
        )
        body = self.today()
        self.assertNotIn("Guard trench edge 2366", body)
        self.assertIn("Cover trench crossing 2367", body)
        self.assertIn("1 day overdue", body)


if __name__ == "__main__":
    unittest.main()
