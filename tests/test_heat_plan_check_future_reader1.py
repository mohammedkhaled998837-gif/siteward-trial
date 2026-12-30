"""Heat-plan check dated tomorrow is refused (real day).

Hand expectation, today pinned 2027-01-11: a check dated
2027-01-12 (tomorrow, the one-day typo) cannot have happened,
so it is refused naming the date and checks stay exactly 0 —
water/shade/rest/emergency do not read checked before anyone
looked. A check dated today 2027-01-11 records, checks
exactly 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanCheckFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Heat Site",
                "opened_date": "2027-01-04",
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

    def check(self, check_date):
        return self.c.post(
            "/heat-plan",
            {
                "check_id": "HP-1",
                "site_id": "1",
                "check_date": check_date,
                "shift": "day",
                "checked_by": "Dina",
                "water_status": "ready",
                "shade_status": "ready",
                "rest_status": "ready",
                "emergency_status": "ready",
                "corrective_action": "",
                "notes": "",
            },
        )

    def test_future_check_refused(self):
        _status, _h, body = self.check("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_plan_checks"), [(0,)])

        status, _h, body = self.check("2027-01-11")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM heat_plan_checks"), [(1,)])
