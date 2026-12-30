"""Equipment assignment/return dated tomorrow are refused (real day).

Hand expectation, today pinned 2027-01-11: ladder L-9 inspected
pass 2027-01-11 on a 30-day basis is cleared. Assigning it dated
2027-01-12 (tomorrow, the one-day typo) cannot have happened, so
it is refused naming the date and assignments stay exactly 0.
Assigning dated today records, open assignments exactly 1.
Returning it dated 2027-01-12 is refused naming the date and it
stays open (open exactly 1); returning dated today records, open
exactly 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
    "W1,Worker One,Fitter,Eq Site,2027-01-04,2001-07-08,F,employee,yes\n"
)


class EquipmentAssignReturnFutureReader1Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Eq Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Eq Site",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        status, _h, body = self.c.post(
            "/equipment",
            {
                "item_id": "L-9",
                "kind": "ladder",
                "description": "ladder desc",
                "site": "Eq Site",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.pk = self.sql("SELECT id FROM equipment_items WHERE item_id='L-9'")[0][0]
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-11",
                "inspector": "Dina",
                "result": "pass",
                "notes": "",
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

    def open_count(self):
        return self.sql(
            "SELECT COUNT(*) FROM equipment_assignments WHERE returned_date=''"
        )[0][0]

    def test_future_assign_and_return_refused(self):
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W1", "assigned_date": "2027-01-12"},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(0,)])

        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/assign",
            {"employee_id": "W1", "assigned_date": "2027-01-11"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.open_count(), 1)

        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-12", "note": ""},
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("2027-01-12", body)
        self.assertEqual(self.open_count(), 1)

        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/return",
            {"returned_date": "2027-01-11", "note": ""},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.assertEqual(self.open_count(), 0)
