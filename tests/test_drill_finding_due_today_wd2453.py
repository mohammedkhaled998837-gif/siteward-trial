"""Drill finding due today named on Today (wd2453).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2453 at Alpha Yard held 2027-01-05, cadence 90 days.
Finding "Exit sign dark2453", owner Sara2453, due 2027-01-11:
due today, not overdue, named on Today. Finding due
2027-01-12 is not named. Finding due 2027-01-10 is 1 day
overdue, named in the overdue card only. Converting the
due-today finding clears it from Today.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillFindingDueTodayWd2453Tests(unittest.TestCase):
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
            "/drills",
            {
                "drill_id": "DR-2453",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona",
                "scenario": "warehouse fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "20",
                "accounted_headcount": "20",
                "cadence_days": "90",
                "notes": "",
            },
        )

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def finding(self, text, owner, due):
        self.post_ok(
            "/drills/1",
            {"form": "finding", "finding": text, "owner": owner, "due_date": due},
        )

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_finding_due_today_named_until_converted(self):
        self.finding("Exit sign dark2453", "Sara2453", "2027-01-11")
        self.finding("Paint handrail2453", "Omar2453", "2027-01-12")
        self.finding("Test alarm2453", "Mona2453", "2027-01-10")

        body = self.today()
        self.assertIn("Drill findings due today", body)
        self.assertIn("Exit sign dark2453", body)
        self.assertIn("Sara2453", body)
        self.assertIn("due today", body)
        self.assertNotIn("Paint handrail2453", body)
        self.assertIn("Test alarm2453", body)
        self.assertIn("1 day overdue", body)
        self.assertEqual(body.count("Exit sign dark2453"), 1)
        self.assertEqual(body.count("Test alarm2453"), 1)

        body = self.today(self.client())
        self.assertIn("Exit sign dark2453", body)

        conn = sqlite3.connect(self.db)
        finding_id = conn.execute(
            "SELECT id FROM drill_findings WHERE finding='Exit sign dark2453'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": str(finding_id),
                "title": "Replace exit sign2453",
                "owner": "Sara2453",
                "due_date": "2027-01-11",
            },
        )
        body = self.today()
        self.assertNotIn("Exit sign dark2453", body)
        self.assertIn("Test alarm2453", body)


if __name__ == "__main__":
    unittest.main()
