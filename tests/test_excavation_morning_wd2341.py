"""QUEUE job28: excavation inspection due named on Today.

Hand expectation, written before running. Today 2027-01-11.
Daily inspection (29 CFR 1926.651(k)(1)): EX-2341 opened and
inspected safe 2027-01-09, so on 2027-01-11 its last inspection
was 2 days ago and today's inspection is still due; Today must
name it with site and last-inspected date until an inspection
is recorded. EX-2342 opened and inspected 2027-01-11: not in
the card. Recording EX-2341 inspected 2027-01-11 clears it.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationMorningWd2341Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, excavation_id, opened):
        self.post_ok(
            "/excavations",
            {
                "excavation_id": excavation_id,
                "site_id": "1",
                "location": "North trench",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": opened,
                "notes": "",
            },
        )

    def inspect(self, pk, when):
        self.post_ok(
            f"/excavations/{pk}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Dana",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_due_excavation_on_today_until_inspected(self):
        self.add("EX-2341", "2027-01-09")
        self.add("EX-2342", "2027-01-11")
        self.inspect(1, "2027-01-09")
        self.inspect(2, "2027-01-11")

        body = self.today()
        self.assertIn("Excavations not inspected today", body)
        self.assertIn("EX-2341", body)
        self.assertIn("Alpha", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2 days", body)
        self.assertNotIn("EX-2342", body)

        # Reopening the app keeps it on the morning list.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("EX-2341", self.today())

        self.inspect(1, "2027-01-11")
        self.assertNotIn("EX-2341", self.today())


if __name__ == "__main__":
    unittest.main()
