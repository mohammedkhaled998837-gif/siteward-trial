"""Breaker729 defects: one worker's hours across sites could total
more than the period holds (600 + 600 in a 672-hour period imported,
inflating the rate denominator), and a superscript digit (isdigit()
true, int() ValueError) returned 500 on worker company_id and on the
300A figures, while Arabic-Indic 300A figures were stored verbatim.

Hand calc: 2046-08-01..28 is 28 days = 672 hours. 600 + 600 = 1200
is impossible for one worker; 40 + 40 split across sites is real
split work and imports. 48 + 48 inside 2046-08-01..02 (48 hours)
is impossible however the wider row is spread.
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
SITES = {"Quay733", "Yard733", "Pier733"}


def parse(text, existing=()):
    return parse_hours(
        text,
        site_names=SITES,
        employee_ids={"W733-1"},
        existing_keys=set(),
        slash_format="DMY",
        grain="worker",
        existing_periods=existing,
    )


class CrossSiteHoursTests(unittest.TestCase):
    def test_same_period_across_sites_over_period_hours_refused(self):
        rows, errors, _d = parse(
            HEADER
            + (
                "W733-1,Quay733,2046-08-01,2046-08-28,600\n"
                "W733-1,Yard733,2046-08-01,2046-08-28,600\n"
            )
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 3", errors[0])
        self.assertIn("W733-1", errors[0])
        self.assertIn("1200", errors[0])
        self.assertIn("672", errors[0])

    def test_legitimate_split_across_sites_imports(self):
        rows, errors, _d = parse(
            HEADER
            + (
                "W733-1,Quay733,2046-08-01,2046-08-28,40\n"
                "W733-1,Yard733,2046-08-01,2046-08-28,40\n"
            )
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 2)

    def test_exactly_period_hours_across_sites_imports(self):
        rows, errors, _d = parse(
            HEADER
            + (
                "W733-1,Quay733,2046-08-01,2046-08-28,600\n"
                "W733-1,Yard733,2046-08-01,2046-08-28,72\n"
            )
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 2)

    def test_impossible_subwindow_refused_named(self):
        # The wide row can spread over 28 days, but 48 + 48 both sit
        # inside 2046-08-01..02, which holds only 48 hours.
        rows, errors, _d = parse(
            HEADER
            + (
                "W733-1,Quay733,2046-08-01,2046-08-28,100\n"
                "W733-1,Yard733,2046-08-01,2046-08-02,48\n"
                "W733-1,Pier733,2046-08-01,2046-08-02,48\n"
            )
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 4", errors[0])
        self.assertIn("96", errors[0])
        self.assertIn("48", errors[0])

    def test_existing_hours_at_other_site_count_toward_total(self):
        rows, errors, _d = parse(
            HEADER + "W733-1,Yard733,2046-08-01,2046-08-28,600\n",
            existing=[("W733-1", "Quay733", "2046-08-01", "2046-08-28", "600")],
        )
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("1200", errors[0])
        self.assertIn("672", errors[0])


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
        for name in ("Quay733", "Yard733"):
            status, _h, _b = self.c.post(
                "/sites",
                {
                    "name": name,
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
            b"W733-1,Worker733 One,Carpenter,Quay733,"
            b"2046-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query, params).fetchall()
        finally:
            conn.close()

    def test_hours_edit_across_sites_over_period_refused(self):
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('W733-1',?,'2046-08-01',"
            "'2046-08-28','40')",
            [(1,), (2,)],
        )
        conn.commit()
        conn.close()
        # 650 alone fits the 672-hour period; with the other site's
        # 40 the worker would total 690. Refused, nothing changed.
        status, _h, body = self.c.post("/hours/1/edit", {"hours": "650"})
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("690", body)
        self.assertIn("672", body)
        self.assertIn("Nothing changed", body)
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries ORDER BY id"), [("40",), ("40",)]
        )
        # Exactly 672 in total still saves.
        status, _h, _b = self.c.post("/hours/1/edit", {"hours": "632"})
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT hours FROM hours_entries WHERE id=1"), [("632",)]
        )

    def test_worker_company_superscript_refused_named_not_500(self):
        status, _h, body = self.c.post(
            "/workers/W733-1",
            {
                "employee_id": "W733-1",
                "full_name": "Worker733 One",
                "job_title": "Carpenter",
                "site_id": "1",
                "hire_date": "2046-01-01",
                "employment_type": "employee",
                "company_id": "²",
                "day_to_day_supervised": "yes",
            },
        )
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("Choose a company", body)
        self.assertEqual(
            self.sql("SELECT company_id, full_name FROM workers"),
            [(None, "Worker733 One")],
        )

    def test_300a_superscript_refused_named_nothing_saved(self):
        for field in ("annual_average_employees", "total_hours_worked"):
            values = {"annual_average_employees": "10", "total_hours_worked": "2000"}
            values[field] = "²"
            status, _h, body = self.c.post("/forms/300a?site=1&year=2046", values)
            self.assertFalse(status.startswith("500"), (field, status))
            self.assertIn(field, body)
            self.assertIn("whole number", body)
        self.assertEqual(self.sql("SELECT * FROM annual_summaries"), [])

    def test_300a_arabic_indic_stored_canonical(self):
        status, _h, _b = self.c.post(
            "/forms/300a?site=1&year=2046",
            {"annual_average_employees": "١٠", "total_hours_worked": "٢٠٠٠"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT annual_average_employees, "
                "total_hours_worked FROM annual_summaries"
            ),
            [("10", "2000")],
        )


if __name__ == "__main__":
    unittest.main()
