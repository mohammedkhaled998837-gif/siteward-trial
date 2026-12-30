"""Excavation inspection dated tomorrow is refused (real day).

Hand expectation, today pinned 2027-01-11: EX-1 opened
2027-01-09. An inspection dated 2027-01-12 (tomorrow, the
one-day typo) cannot have happened, so it is refused naming
the date and inspections stay exactly 0 — the trench does not
read inspected before anyone looked. An inspection dated
today 2027-01-11 records, inspections exactly 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationInspectedFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Trench Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        status, _h, body = self.c.post(
            "/excavations",
            {
                "excavation_id": "EX-1",
                "site_id": "1",
                "location": "North trench",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-09",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.pk = self.sql("SELECT id FROM excavations WHERE excavation_id='EX-1'")[0][
            0
        ]

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def inspect(self, inspected_date):
        return self.c.post(
            f"/excavations/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": inspected_date,
                "competent_person": "Dana",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )

    def test_future_inspection_refused(self):
        _status, _h, body = self.inspect("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), [(0,)]
        )

        status, _h, body = self.inspect("2027-01-11")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), [(1,)]
        )
