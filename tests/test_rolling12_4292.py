"""Rolling 12-month TRIR/DART beside the period rates, hand first.

Period 2027-04-01..2027-04-30, so the rolling window is
2026-05-01..2027-04-30. Hours: Apr 2027 5,000 and Jun 2026
10,000 inside the window, Apr 2026 50,000 outside it.
Cases: H in Apr 2027 and I in Jun 2026 inside, H in Apr 2026
outside. Rolling hours 15,000, recordable 2, DART 2, so rolling
TRIR = DART rate = 2 x 200,000 / 15,000 = 26.67, while the
period TRIR stays 1 x 200,000 / 5,000 = 40.00. At zero window
hours the rolling rates are undefined, never 0.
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


class Rolling12Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Rolling Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2026-01-01")
        self.c.post("/sites", fields)
        conn = sqlite3.connect(self.db)
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        for start, end, hours in (
            ("2026-04-01", "2026-04-30", "50000"),
            ("2026-06-01", "2026-06-30", "10000"),
            ("2027-04-01", "2027-04-30", "5000"),
        ):
            conn.execute(
                "INSERT INTO hours_entries(employee_id,site_id,period_start,"
                "period_end,hours) VALUES('',?,?,?,?)",
                (self.site, start, end, hours),
            )
        for num, outcome, when in (
            ("2026-01", "H", "2026-04-10"),
            ("2026-02", "I", "2026-06-10"),
            ("2027-01", "H", "2027-04-10"),
        ):
            conn.execute(
                "INSERT INTO incidents(case_number,employee_name,site_id,"
                "incident_date,description,case_type,privacy_case,decided,"
                "recordable,outcome,days_away,restriction_days) "
                "VALUES(?,'Worker',?,?,'case','injury',0,1,1,?,1,0)",
                (num, self.site, when, outcome),
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_rolling12_screen_and_csv(self):
        status, _h, body = self.c.request(
            "GET", "/reports?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Rolling 12 months (2026-05-01 to 2027-04-30)", body)
        self.assertIn("Rolling TRIR = 2 × 200,000 ÷ 15000", body)
        self.assertIn("Rolling DART rate = 2 × 200,000 ÷ 15000", body)
        self.assertIn("<b>26.67</b>", body)
        self.assertIn("<b>40.00</b>", body)
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["rolling12_start"], "2026-05-01")
        self.assertEqual(rows[0]["rolling12_end"], "2027-04-30")
        self.assertEqual(rows[0]["rolling12_hours"], "15000")
        self.assertEqual(rows[0]["rolling12_recordable_cases"], "2")
        self.assertEqual(rows[0]["rolling12_dart_cases"], "2")
        self.assertEqual(rows[0]["rolling12_trir"], "26.67")
        self.assertEqual(rows[0]["rolling12_dart_rate"], "26.67")

    def test_rolling12_undefined_at_zero_window_hours(self):
        conn = sqlite3.connect(self.db)
        conn.execute("DELETE FROM hours_entries WHERE period_start>='2026-05-01'")
        conn.commit()
        conn.close()
        status, _h, body = self.c.request(
            "GET", "/reports?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Rolling TRIR = 2 × 200,000 ÷ 0", body)
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["rolling12_hours"], "0")
        self.assertEqual(rows[0]["rolling12_recordable_cases"], "2")
        self.assertEqual(rows[0]["rolling12_trir"], "—")
        self.assertEqual(rows[0]["rolling12_dart_rate"], "—")


if __name__ == "__main__":
    unittest.main()
