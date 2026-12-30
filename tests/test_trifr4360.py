"""TRIFR per million hours beside LTIFR, hand-calculated first.

April 2027, 20,000 hours. Cases: G x1 (fatality), H x2 (days
away), I x1 (restricted), J x1 (other recordable). The chosen
TRIR numerator is H + I + J, so the TRIFR numerator is 4 (the
death is excluded by that choice, exactly as in TRIR).
TRIFR = 4 x 1,000,000 / 20,000 = 200.00, distinct from
TRIR 40.00 and LTIFR 150.00 on the same figures.
At zero hours the TRIFR is undefined, never 0.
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


class TrifrTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "TRIFR Co",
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

    def test_trifr_screen_and_csv(self):
        status, _h, body = self.c.request(
            "GET", "/reports?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("TRIFR (H + I + J (forms-package worksheet)) = 4", body)
        self.assertIn("× 1,000,000 ÷ 20000", body)
        self.assertIn("<b>200.00</b>", body)
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["trifr"], "200.00")
        self.assertEqual(rows[0]["ltifr"], "150.00")

    def test_trifr_undefined_at_zero_hours(self):
        conn = sqlite3.connect(self.db)
        conn.execute("DELETE FROM hours_entries")
        conn.commit()
        conn.close()
        status, _h, body = self.c.request(
            "GET", "/reports?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("TRIFR (H + I + J (forms-package worksheet)) = 4", body)
        self.assertIn("× 1,000,000 ÷ 0", body)
        status, _h, body = self.c.request(
            "GET", "/reports.csv?start=2027-04-01&end=2027-04-30"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(rows[0]["trifr"], "—")


if __name__ == "__main__":
    unittest.main()
