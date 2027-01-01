"""Respelled drill finding is the same finding (wd41000).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-41000 at Alpha Yard held 2027-01-05, cadence 90 days,
evacuation 240 seconds, expected 25, accounted 23. Finding
"Exit blocked41000", owner "Omar 41000", due 2027-01-20:
findings stand 1. Resubmitting it written "exit  blocked41000"
with owner "omar   41000" and the same due date must be refused
naming the standing finding, and findings stay 1. A different
finding "Paint handrail41000", same owner and due date, stands:
findings 2. The same finding and owner due 2027-01-21 is a
different commitment: findings 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillFindingRespelledWd41000Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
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
                "drill_id": "DR-41000",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona41000",
                "scenario": "warehouse fire41000",
                "assembly_point": "Gate A",
                "evacuation_seconds": "240",
                "expected_headcount": "25",
                "accounted_headcount": "23",
                "cadence_days": "90",
                "notes": "",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return body

    def finding(self, text, owner, due):
        return self.c.post(
            "/drills/1",
            {"form": "finding", "finding": text, "owner": owner, "due_date": due},
        )

    def findings(self):
        conn = sqlite3.connect(self.db)
        count = conn.execute("SELECT COUNT(*) FROM drill_findings").fetchone()[0]
        conn.close()
        return count

    def test_respelled_finding_refused_not_counted_twice(self):
        status, _h, _b = self.finding("Exit blocked41000", "Omar 41000", "2027-01-20")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.findings(), 1)

        status, _h, body = self.finding(
            "exit  blocked41000", "omar   41000", "2027-01-20"
        )
        self.assertIn("Exit blocked41000", body)
        self.assertIn("not counted twice", body)
        self.assertEqual(self.findings(), 1)

        status, _h, _b = self.finding("Paint handrail41000", "Omar 41000", "2027-01-20")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.findings(), 2)

        status, _h, _b = self.finding("Exit blocked41000", "Omar 41000", "2027-01-21")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.findings(), 3)


if __name__ == "__main__":
    unittest.main()
