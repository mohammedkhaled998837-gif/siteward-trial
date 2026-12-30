"""Hours for a wrong-year period must be refused by line.

Hours are actual hours worked, the denominator of every rate, but a
period ending in 2099 imported and stranded the real month with no
hours. Hand calc: today 2027-04-15 + 366 days = 2028-04-15 (leap
Feb 2028 inside), so a period ending 2028-04-15 imports and one
ending 2028-04-16 or 2099-01-28 is refused naming the date.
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
TODAY = date(2027, 4, 15)


def parse(text, grain="worker"):
    return parse_hours(
        text,
        site_names={"Quay2122"},
        employee_ids={"W2122"},
        existing_keys=set(),
        slash_format="DMY",
        grain=grain,
        today=TODAY,
        future_horizon_days=366,
    )


class HoursHorizonTests(unittest.TestCase):
    def test_wrong_year_period_refused_named(self):
        rows, errors, _d = parse(HEADER + "W2122,Quay2122,2099-01-01,2099-01-28,160\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2", errors[0])
        self.assertIn("2099-01-28", errors[0])
        self.assertIn("366", errors[0])

    def test_boundary_period_end_imports(self):
        rows, errors, _d = parse(HEADER + "W2122,Quay2122,2028-03-19,2028-04-15,160\n")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["hours"], "160")

    def test_one_day_past_boundary_refused(self):
        rows, errors, _d = parse(HEADER + "W2122,Quay2122,2028-03-20,2028-04-16,160\n")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("2028-04-16", errors[0])

    def test_normal_period_imports_and_site_grain_guarded(self):
        rows, errors, _d = parse(HEADER + "W2122,Quay2122,2027-03-01,2027-03-28,160\n")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        rows, errors, _d = parse(
            "site,period_start,period_end,hours_worked\n"
            "Quay2122,2099-01-01,2099-01-28,4000\n",
            grain="site",
        )
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("2099-01-28", errors[0])

    def test_http_import_refuses_wrong_year_stores_nothing(self):
        fd, db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        try:
            client = Client(SitewardApp(db, today_fn=lambda: TODAY))
            client.post(
                "/settings",
                {
                    "rule_set": "US-OSHA-1904",
                    "company_name": "Test Co2122",
                    "import_date_format": "DMY",
                    "hours_grain": "worker",
                    "future_date_horizon_days": "366",
                },
            )
            client.post(
                "/sites",
                {
                    "name": "Quay2122",
                    "opened_date": "2027-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
            _s, _h, body = client.post(
                "/import/roster",
                {"encoding": "utf-8"},
                files={
                    "file": (
                        "roster2122.csv",
                        (
                            b"employee_id,full_name,job_title,site,"
                            b"hire_date,employment_type\n"
                            b"W2122,Nadia2122,Carpenter,Quay2122,"
                            b"2027-01-04,employee\n"
                        ),
                    )
                },
            )
            self.assertIn("1 added", body)
            _s, _h, body = client.post(
                "/import/hours",
                {"encoding": "utf-8"},
                files={
                    "file": (
                        "hours2122.csv",
                        (
                            HEADER + "W2122,Quay2122,2099-01-01,2099-01-28,160\n"
                        ).encode(),
                    )
                },
            )
            self.assertIn("0 imported", body)
            self.assertIn("2099-01-28", body)
            conn = sqlite3.connect(db)
            count = conn.execute("SELECT COUNT(*) FROM hours_entries").fetchone()[0]
            conn.close()
            self.assertEqual(count, 0)
            _s, _h, body = client.post(
                "/import/hours",
                {"encoding": "utf-8"},
                files={
                    "file": (
                        "hours2122b.csv",
                        (
                            HEADER + "W2122,Quay2122,2027-03-01,2027-03-28,160\n"
                        ).encode(),
                    )
                },
            )
            self.assertIn("1 row(s)", body)
            conn = sqlite3.connect(db)
            total = conn.execute(
                "SELECT COUNT(*), SUM(CAST(hours AS REAL)) FROM hours_entries"
            ).fetchone()
            conn.close()
            self.assertEqual(total, (1, 160.0))
        finally:
            os.unlink(db)


if __name__ == "__main__":
    unittest.main()
