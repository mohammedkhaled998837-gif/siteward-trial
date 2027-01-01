"""An older month's hours stay correctable from the Hours screen.

Hand calculation: 21 workers x 160 January hours = 3360 hours and
1 recordable January case, so TRIR = 200,000 / 3360 = 59.52.
Payroll then corrects E001 January from 160 to 80 hours: January
is 3280 hours and TRIR = 200,000 / 3280 = 60.98. With 200 later
February entries also recorded (221 in all), the January entry is
outside the latest 200, so the screen must let the manager reach
it by month (and by page) instead of stranding the correction.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class HoursOldMonthReachableTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 11, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha", opened_date="2027-01-01")
        )
        conn = sqlite3.connect(self.db)
        site = conn.execute("SELECT id FROM sites").fetchone()[0]
        for i in range(1, 22):
            conn.execute(
                "INSERT INTO hours_entries(employee_id,site_id,"
                "period_start,period_end,hours) VALUES(?,?,"
                "'2027-01-01','2027-01-31','160')",
                (f"E{i:03d}", site),
            )
        for i in range(200):
            conn.execute(
                "INSERT INTO hours_entries(employee_id,site_id,"
                "period_start,period_end,hours) VALUES(?,?,"
                "'2027-02-01','2027-02-28','160')",
                (f"F{i:03d}", site),
            )
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,description,case_type,decided,recordable,"
            "outcome) VALUES('2027-01','Worker One',?,"
            "'2027-01-20','case','injury',1,1,'J')",
            (site,),
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def test_january_entry_reachable_and_correction_moves_rate(self):
        _s, _h, report = self.c.request(
            "GET", "/reports?site=all&start=2027-01-01&end=2027-01-31"
        )
        self.assertIn("3360", report)
        self.assertIn("59.52", report)

        _s, _h, january = self.c.request("GET", "/hours?month=2027-01")
        self.assertIn("/hours/1/edit", january)
        _s, _h, page_two = self.c.request("GET", "/hours?page=2")
        self.assertIn("/hours/1/edit", page_two)

        status, _h, _b = self.c.post("/hours/1/edit", {"hours": "80"})
        self.assertTrue(status.startswith("303"), status)
        _s, _h, report = self.c.request(
            "GET", "/reports?site=all&start=2027-01-01&end=2027-01-31"
        )
        self.assertIn("3280", report)
        self.assertIn("60.98", report)

    def test_bad_month_and_page_named_no_rows_substituted(self):
        _s, _h, body = self.c.request("GET", "/hours?month=2027-13")
        self.assertIn("2027-13", body)
        self.assertNotIn("/hours/1/edit", body)
        _s, _h, body = self.c.request("GET", "/hours?page=0")
        self.assertIn("page", body.lower())
        self.assertNotIn("/hours/221/edit", body)


if __name__ == "__main__":
    unittest.main()
