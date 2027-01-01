"""QUEUE job24: failed equipment named on the Today morning list.

Hand expectation, written before running. Today 2027-01-11.
H-9 harness (before each use) failed inspection 2027-01-09, cut
webbing: out of service for 2 days on 2027-01-11, named on Today
with its site and the fail date until a passing inspection.
L-9 ladder (30 days) passed 2027-01-10: cleared, not in the card.
Assigning H-9 on 2027-01-11 is refused, 0 assignments recorded.
Passing H-9 on 2027-01-11 after repair clears the card and the
assignment then records.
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


class EquipmentMorningQ24Tests(unittest.TestCase):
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

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def add_item(self, item_id, kind, basis, interval=""):
        status, _h, body = self.c.post(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
                "description": kind + " desc",
                "site": "Eq Site",
                "basis": basis,
                "interval_days": interval,
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        return self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[
            0
        ][0]

    def inspect(self, pk, when, result, notes=""):
        return self.c.post(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Dina",
                "result": result,
                "notes": notes,
            },
        )

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_failed_item_on_today_until_passing_inspection(self):
        h = self.add_item("H-9", "harness", "each_use")
        lad = self.add_item("L-9", "ladder", "days", "30")
        self.inspect(h, "2027-01-09", "fail", "cut webbing")
        self.inspect(lad, "2027-01-10", "pass")

        body = self.today()
        self.assertIn("Out of service", body)
        self.assertIn("H-9", body)
        self.assertIn("Eq Site", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2 days", body)
        self.assertNotIn("L-9", body)

        status, _h, _b = self.c.post(
            f"/equipment/{h}/assign",
            {"employee_id": "W1", "assigned_date": "2027-01-11"},
        )
        self.assertTrue(status.startswith("400"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(0,)])

        self.inspect(h, "2027-01-11", "pass", "repaired")
        body = self.today()
        self.assertNotIn("H-9", body)

        status, _h, _b = self.c.post(
            f"/equipment/{h}/assign",
            {"employee_id": "W1", "assigned_date": "2027-01-11"},
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_assignments"), [(1,)])


if __name__ == "__main__":
    unittest.main()
