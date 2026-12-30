"""Days-away-from-work (DAFW) rate beside the DART rate.

Worked example first: April 2027, 20,000 hours, cases G x1,
H x2, I x1, J x1. DAFW counts column H only, so the rate is
2 x 200,000 / 20,000 = 20.00, beside DART (H + I = 3) at
30.00. The death, the restricted-only case and the other
recordable case never enter DAFW. Zero hours is undefined,
never 0, and the case count is still shown.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class DafwScreenTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Dafw Co",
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

    def test_screen_and_csv_dafw(self):
        status, _h, body = self.c.request(
            "GET", "/reports?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Days-away cases (column H, DAFW)", body)
        self.assertIn("DAFW rate = 2", body)
        self.assertIn("<b>20.00</b>", body)
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["days_away_cases"], "2")
        self.assertEqual(rows[0]["dafw_rate"], "20.00")
        self.assertEqual(rows[0]["dart_rate"], "30.00")

    def test_zero_hours_undefined_count_shown(self):
        conn = sqlite3.connect(self.db)
        conn.execute("DELETE FROM hours_entries")
        conn.commit()
        conn.close()
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["days_away_cases"], "2")
        self.assertEqual(rows[0]["dafw_rate"], "—")


if __name__ == "__main__":
    unittest.main()
