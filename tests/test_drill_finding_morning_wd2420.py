"""Overdue unconverted drill finding named on Today (wd2420).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2420 at Alpha Yard held 2027-01-05, cadence 90 days:
the drill itself is not overdue. Finding "Exit sign dark2420",
owner Sara2420, due 2027-01-08, never converted: 3 days past
due, named on Today. A finding due 2027-01-20 is absent; one
due today 2027-01-11 is named due today since wd2453 (this
expectation updated then, numbers unchanged). Converting the overdue
finding (action due 2027-01-08) clears the finding card and
the action is named in overdue corrective actions instead.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillFindingMorningWd2420Tests(unittest.TestCase):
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
                "drill_id": "DR-2420",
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

    def test_overdue_unconverted_finding_on_today_until_converted(self):
        self.finding("Exit sign dark2420", "Sara2420", "2027-01-08")
        self.finding("Paint handrail2420", "Omar2420", "2027-01-20")
        self.finding("Test alarm2420", "Mona2420", "2027-01-11")

        body = self.today()
        self.assertIn("Exit sign dark2420", body)
        self.assertIn("DR-2420", body)
        self.assertIn("Alpha Yard", body)
        self.assertIn("Sara2420", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("3 days overdue", body)
        self.assertNotIn("Paint handrail2420", body)
        self.assertIn("Test alarm2420", body)

        body = self.today(self.client())
        self.assertIn("Exit sign dark2420", body)

        conn = sqlite3.connect(self.db)
        finding_id = conn.execute(
            "SELECT id FROM drill_findings WHERE finding='Exit sign dark2420'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": str(finding_id),
                "title": "Replace exit sign2420",
                "owner": "Sara2420",
                "due_date": "2027-01-08",
            },
        )
        body = self.today()
        self.assertNotIn("Exit sign dark2420", body)
        self.assertIn("Replace exit sign2420", body)


if __name__ == "__main__":
    unittest.main()
