"""Heat-plan check before its site opened is refused (real day).

Hand expectation, today pinned 2027-01-11, Alpha opened
2027-01-05: a check dated 2027-01-04 stands before the site
existed, so it is refused naming both dates and checks stay
exactly 0. A check dated the opening day 2027-01-05 records,
checks exactly 1. Correcting that standing check back to
2027-01-04 is refused the same way and the date stays
2027-01-05.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanBeforeOpeningReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha",
                "opened_date": "2027-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def fields(self, check_date):
        return {
            "check_date": check_date,
            "shift": "day",
            "checked_by": "Dina",
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }

    def test_before_opening_refused_create_and_correct(self):
        _status, _h, body = self.c.post(
            "/heat-plan",
            {"check_id": "HP-1", "site_id": "1", **self.fields("2027-01-04")},
        )
        self.assertIn("2027-01-04", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_plan_checks"), [(0,)])

        status, _h, body = self.c.post(
            "/heat-plan",
            {"check_id": "HP-1", "site_id": "1", **self.fields("2027-01-05")},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(
            self.sql("SELECT check_date FROM heat_plan_checks"), [("2027-01-05",)]
        )

        _status, _h, body = self.c.post(
            "/heat-plan/1",
            {
                "form": "correct",
                **self.fields("2027-01-04"),
                "reason": "wrong day typed",
                "actor": "Dina",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("2027-01-04", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(
            self.sql("SELECT check_date FROM heat_plan_checks"), [("2027-01-05",)]
        )
