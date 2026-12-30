"""Median DART days per case beside the severity rate.

Worked example first: April 2027 cases G x1, H with K=4 L=2
(6 days), H with K=1 L=0 (1 day), I with L=3 (3 days), J x1.
DART cases are H + I, so their day counts are 6, 1, 3; sorted
1, 3, 6, the median is 3 days. The death and the other
recordable case never enter. An even count averages the two
middle values: 1, 3, 6, 10 gives 4.5. No DART case is
undefined, never 0.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal

from siteward.pages.reports_monthly import median_dart_days
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class MedianDartUnitTests(unittest.TestCase):
    def test_median_values(self):
        self.assertEqual(median_dart_days([6, 1, 3]), Decimal(3))
        self.assertEqual(median_dart_days([10, 1, 6, 3]), Decimal("4.5"))
        self.assertEqual(median_dart_days([7]), Decimal(7))
        self.assertIsNone(median_dart_days([]))


class MedianDartScreenTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Median Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        conn = sqlite3.connect(self.db)
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('',?,'2027-04-01','2027-04-30',"
            "'20000')",
            (self.site,),
        )
        for num, outcome, k, l_days in (
            ("2027-01", "G", 0, 0),
            ("2027-02", "H", 4, 2),
            ("2027-03", "H", 1, 0),
            ("2027-04", "I", 0, 3),
            ("2027-05", "J", 0, 0),
        ):
            conn.execute(
                "INSERT INTO incidents(case_number,employee_name,site_id,"
                "incident_date,description,case_type,privacy_case,decided,"
                "recordable,outcome,days_away,restriction_days) "
                "VALUES(?,'Worker',?,'2027-04-10','case','injury',0,1,1,?,?,?)",
                (num, self.site, outcome, k, l_days),
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_screen_and_csv_median(self):
        status, _h, body = self.c.request(
            "GET", "/reports?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Median DART days per case", body)
        self.assertIn("<b>3</b>", body)
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["median_dart_days"], "3")
        self.assertEqual(rows[0]["severity_days"], "10")

    def test_no_dart_case_undefined(self):
        conn = sqlite3.connect(self.db)
        conn.execute("DELETE FROM incidents WHERE outcome IN ('H','I')")
        conn.commit()
        conn.close()
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["median_dart_days"], "—")


if __name__ == "__main__":
    unittest.main()
