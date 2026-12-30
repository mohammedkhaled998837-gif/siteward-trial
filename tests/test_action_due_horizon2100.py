"""A new corrective action due in a wrong year must be refused.

Editing an action already refuses a due date more than 3650 days
ahead; creating one accepted due 2099, so the open action would
never surface in the overdue list. Hand calc: today 2028-06-15,
today + 3650 days = 2038-06-13, so 2038-06-13 records and
2038-06-14 is refused; 2099-01-01 is refused naming the date.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionDueHorizonTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co2100",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard2100",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_action(self, title, due):
        return self.c.post(
            "/actions/new",
            {
                "title": title,
                "site_id": "1",
                "owner": "Nadia2100",
                "due_date": due,
            },
        )

    def test_wrong_year_due_date_refused_named_nothing_saved(self):
        status, _h, body = self.post_action("Fix rail2100", "2099-01-01")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2099-01-01", body)
        self.assertIn("3650", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])

    def test_boundary_and_normal_due_dates_record(self):
        # today + 3650 days exactly: still a due date, records.
        status, _h, body = self.post_action("Boundary2100", "2038-06-13")
        self.assertTrue(status.startswith("303"), (status, body))
        # One day past the horizon: refused, nothing added.
        status, _h, body = self.post_action("Past horizon2100", "2038-06-14")
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("2038-06-14", body)
        # An ordinary near due date records.
        status, _h, body = self.post_action("Fix rail2100", "2028-07-01")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT due_date FROM actions ORDER BY id"),
            [("2038-06-13",), ("2028-07-01",)],
        )
