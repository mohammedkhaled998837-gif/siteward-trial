"""QUEUE job28: attendance corrected after hours issued.

Hand calculation BEFORE running. Today 2027-04-15.
Jan-Mar 2027 attendance: Alpha Yard 8000 h/month = 24000,
Beta Yard 4000 h/month = 12000; company 36000 h. One recordable
case in January: TRIR 1*200000/36000 = 5.56.
Issue the three monthlies. Then January Alpha attendance is
corrected 8000 -> 10000 on the Hours screen.
Current quarter: Alpha 26000, Beta 12000, company 38000,
TRIR 200000/38000 = 5.26. Issued January stays frozen
(Alpha 8000 + Beta 4000 = 12000); the quarter reconciliation
names Alpha +2000 and Beta unchanged.
"""

import calendar
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AttendanceCorrectedAfterIssueWd2364Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Attendance Co2364",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2364",
                "safety_manager_since": "2027-01-01",
            },
        )
        for name in ("Alpha Yard2364", "Beta Yard2364"):
            self.post(
                "/sites",
                {
                    "name": name,
                    "is_establishment": "1",
                    "opened_date": "2027-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "shared_log_with": "",
                    "street_address": "1 Yard Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "industry_description": "Construction",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                },
            )
        self.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "roster.csv",
                    (
                        b"employee_id,full_name,job_title,site,hire_date,"
                        b"employment_type\nE2364,Worker2364,Carpenter,"
                        b"Alpha Yard2364,2026-01-01,employee\n"
                    ),
                )
            },
            ok200=True,
        )
        for month in (1, 2, 3):
            end = calendar.monthrange(2027, month)[1]
            rows = "".join(
                f"{site},2027-{month:02d}-01,2027-{month:02d}-{end},{hours}\n"
                for site, hours in (("Alpha Yard2364", 8000), ("Beta Yard2364", 4000))
            )
            self.post(
                "/import/hours",
                {"encoding": "utf-8"},
                files={
                    "file": (
                        f"hours-{month}.csv",
                        ("site,period_start,period_end,hours_worked\n" + rows).encode(),
                    )
                },
                ok200=True,
            )
        conn = sqlite3.connect(self.db)
        self.alpha_id = conn.execute(
            "SELECT id FROM sites WHERE name='Alpha Yard2364'"
        ).fetchone()[0]
        self.jan_alpha_hours = conn.execute(
            "SELECT id FROM hours_entries WHERE site_id=? "
            "AND period_start='2027-01-01'",
            (self.alpha_id,),
        ).fetchone()[0]
        conn.close()
        self.post(
            "/incidents/new",
            {
                "worker_employee_id": "E2364",
                "site_id": str(self.alpha_id),
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "location": "Yard",
                "description": "Cut2364",
                "body_part": "arm",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post(self, path, fields, files=None, ok200=False):
        status, headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return headers, body

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:400]))
        return body

    def test_correction_after_issue_frozen_issued_current_named(self):
        jan_url = ""
        for month in (1, 2, 3):
            end = calendar.monthrange(2027, month)[1]
            headers, _body = self.post(
                "/reports/issue",
                {
                    "start": f"2027-{month:02d}-01",
                    "end": f"2027-{month:02d}-{end}",
                    "reason": "",
                },
            )
            if month == 1:
                jan_url = headers["Location"]
        issued_jan = self.get(jan_url)
        self.assertIn("12000", issued_jan)

        quarter = self.get("/reports/quarter?year=2027&quarter=1")
        for text in ("36000", "5.56", "24000", "12000"):
            self.assertIn(text, quarter)

        # Attendance correction after issue, Hours screen itself.
        self.post(f"/hours/{self.jan_alpha_hours}/edit", {"hours": "10000"})

        def sans_tokens(body):
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans_tokens(issued_jan), sans_tokens(self.get(jan_url)))

        quarter = self.get("/reports/quarter?year=2027&quarter=1")
        for text in ("38000", "5.26", "26000", "+2000"):
            self.assertIn(text, quarter)


if __name__ == "__main__":
    unittest.main()
