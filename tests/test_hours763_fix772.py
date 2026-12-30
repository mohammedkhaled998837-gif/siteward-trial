"""Breaker763 defect: hours for a period before the worker's
hire_date imported (hired 2046-06-01, January hours 40), inflating
the rate denominator with hours nobody employed yet could work.
Site-opened and incident-before-hire were guarded named; hours
versus hire was not.

A period starting before hire is refused by line naming the hire
date — including one straddling it, because splitting the hours at
the hire date would invent how many fell on each side. A period
starting on or after the hire date imports normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.importing import parse_hours
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"
HIRE = {"W772-1": "2046-06-01"}


def parse(text, hire_dates=HIRE, grain="worker"):
    return parse_hours(
        text,
        site_names={"Quay772"},
        employee_ids={"W772-1"},
        existing_keys=set(),
        slash_format="DMY",
        grain=grain,
        hire_dates=hire_dates,
    )


class HoursBeforeHireTests(unittest.TestCase):
    def test_period_before_hire_refused_named(self):
        rows, errors, _d = parse(HEADER + "W772-1,Quay772,2046-01-01,2046-01-28,40\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2", errors[0])
        self.assertIn("W772-1", errors[0])
        self.assertIn("2046-06-01", errors[0])
        self.assertIn("2046-01-01", errors[0])

    def test_period_straddling_hire_refused_no_split_invented(self):
        rows, errors, _d = parse(HEADER + "W772-1,Quay772,2046-05-25,2046-06-07,80\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2", errors[0])
        self.assertIn("2046-06-01", errors[0])

    def test_period_starting_on_hire_date_imports(self):
        rows, errors, _d = parse(HEADER + "W772-1,Quay772,2046-06-01,2046-06-28,160\n")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["hours"], "160")

    def test_period_after_hire_imports(self):
        rows, errors, _d = parse(HEADER + "W772-1,Quay772,2046-07-01,2046-07-28,160\n")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)

    def test_identity_variant_id_still_checked_against_hire(self):
        rows, errors, _d = parse(HEADER + "w772-1,Quay772,2046-01-01,2046-01-28,40\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("2046-06-01", errors[0])

    def test_no_hire_date_recorded_no_refusal(self):
        rows, errors, _d = parse(
            HEADER + "W772-1,Quay772,2046-01-01,2046-01-28,40\n", hire_dates={}
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)

    def test_site_grain_unaffected(self):
        rows, errors, _d = parse(
            "site,period_start,period_end,hours_worked\n"
            "Quay772,2046-01-01,2046-01-28,4000\n",
            grain="site",
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)

    def test_mixed_file_reports_line_and_keeps_valid_row(self):
        rows, errors, _d = parse(
            HEADER
            + (
                "W772-1,Quay772,2046-06-01,2046-06-28,160\n"
                "W772-1,Quay772,2046-01-01,2046-01-28,40\n"
            )
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["line"], 2)
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 3", errors[0])


class ScreenTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, _b = self.c.post(
            "/sites",
            {
                "name": "Quay772",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2046-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"W772-1,Worker772 One,Carpenter,Quay772,"
            b"2046-06-01,employee\n"
        )
        _s, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.assertIn("1 added", body)

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query, params).fetchall()
        finally:
            conn.close()

    def test_hours_before_hire_zero_imported_then_valid_imports(self):
        bad = (HEADER + "W772-1,Quay772,2046-01-01,2046-01-28,40\n").encode()
        status, _h, body = self.c.post(
            "/import/hours", {"encoding": "utf-8"}, files={"file": ("hours.csv", bad)}
        )
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("0 imported", body)
        self.assertIn("Line 2", body)
        self.assertIn("2046-06-01", body)
        self.assertEqual(self.sql("SELECT * FROM hours_entries"), [])
        good = (HEADER + "W772-1,Quay772,2046-06-01,2046-06-28,160\n").encode()
        _s, _h, body = self.c.post(
            "/import/hours", {"encoding": "utf-8"}, files={"file": ("hours2.csv", good)}
        )
        self.assertIn("Hours imported: 1", body)
        self.assertEqual(self.sql("SELECT hours FROM hours_entries"), [("160",)])


if __name__ == "__main__":
    unittest.main()
