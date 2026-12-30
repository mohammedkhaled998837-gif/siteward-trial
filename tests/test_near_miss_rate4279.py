"""Near-miss rate: live near misses x 200,000 / hours beside TRIR/DART.

Hand example: 10,000 hours in April 2027 at one site; 3 live near
misses reported in April at that site, plus 1 hazard report, 1
withdrawn near miss, and 1 near miss reported in May (all excluded).
Rate = 3 x 200,000 / 10,000 = 60.00. Zero hours: count 3 still
shown, rate undefined (—), never 0. A near miss is not a recordable
case, so recordable cases stay 0.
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


class NearMissRateTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Near Miss Co",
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
            "'10000')",
            (self.site,),
        )
        for report_id, kind, reported, withdrawn in (
            ("NM-1", "near_miss", "2027-04-03", 0),
            ("NM-2", "near_miss", "2027-04-10", 0),
            ("NM-3", "near_miss", "2027-04-20", 0),
            ("HZ-1", "hazard", "2027-04-05", 0),
            ("NM-4", "near_miss", "2027-04-06", 1),
            ("NM-5", "near_miss", "2027-05-01", 0),
        ):
            conn.execute(
                "INSERT INTO hazard_reports(report_id,kind,site_id,"
                "reported_date,reporter,location,description,"
                "immediate_action,withdrawn,withdraw_reason) "
                "VALUES(?,?,?,?,?,'Gate','nearly','stopped',?,?)",
                (
                    report_id,
                    kind,
                    self.site,
                    reported,
                    "Omar",
                    withdrawn,
                    "duplicate" if withdrawn else "",
                ),
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_near_miss_rate_screen_and_csv(self):
        _s, _h, body = self.c.request(
            "GET", f"/reports?start=2027-04-01&end=2027-04-30&site={self.site}"
        )
        self.assertIn("Near-miss rate", body)
        self.assertIn("60.00", body)
        _s, _h, text = self.c.request(
            "GET",
            f"/reports.csv?start=2027-04-01&end=2027-04-30&site={self.site}",
        )
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["near_misses"], "3")
        self.assertEqual(rows[0]["near_miss_rate"], "60.00")
        self.assertEqual(rows[0]["recordable_cases"], "0")

    def test_near_miss_rate_undefined_zero_hours(self):
        conn = sqlite3.connect(self.db)
        conn.execute("DELETE FROM hours_entries")
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request(
            "GET", f"/reports?start=2027-04-01&end=2027-04-30&site={self.site}"
        )
        self.assertIn("Near-miss rate", body)
        self.assertNotIn("60.00", body)
        _s, _h, text = self.c.request(
            "GET",
            f"/reports.csv?start=2027-04-01&end=2027-04-30&site={self.site}",
        )
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(rows[0]["near_misses"], "3")
        self.assertEqual(rows[0]["near_miss_rate"], "—")


if __name__ == "__main__":
    unittest.main()
