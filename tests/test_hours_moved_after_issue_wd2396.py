"""Hours moved between two sites after the month was issued.

Hand calculation BEFORE running. Today 2027-02-10.
January 2027 hours: Alpha Yard2396 8000, Beta Yard2396 4000,
company 12000. One recordable J case at Alpha on 2027-01-10:
Alpha TRIR = 200000/8000 = 25.00, Beta 0.00,
company = 200000/12000 = 16.67.
Issue January, then 2000 of Alpha's hours are found to belong to
Beta and are moved on the hours screen (Alpha 8000 -> 6000,
Beta 4000 -> 6000). Current January must read Alpha 6000 hours /
33.33, Beta 6000 hours / 0.00, company still 12000 hours /
16.67: the hours moved, they were not created or lost, and the
site hours still sum to the company total. The issued January
copy stays frozen naming the issued figures, byte-identical sans
form tokens, and both corrections are named under Corrections.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HoursMovedAfterIssueWd2396Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Hours Move Co2396",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2396",
                "safety_manager_since": "2027-01-01",
            },
        )
        for name in ("Alpha Yard2396", "Beta Yard2396"):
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
                        b"employment_type\nE2396,Worker2396,Carpenter,"
                        b"Alpha Yard2396,2026-01-01,employee\n"
                    ),
                )
            },
            ok200=True,
        )
        rows = (
            "Alpha Yard2396,2027-01-01,2027-01-31,8000\n"
            "Beta Yard2396,2027-01-01,2027-01-31,4000\n"
        )
        self.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours.csv",
                    ("site,period_start,period_end,hours_worked\n" + rows).encode(),
                )
            },
            ok200=True,
        )
        conn = sqlite3.connect(self.db)
        self.site_id = {
            name: conn.execute("SELECT id FROM sites WHERE name=?", (name,)).fetchone()[
                0
            ]
            for name in ("Alpha Yard2396", "Beta Yard2396")
        }
        self.entry_id = {
            name: conn.execute(
                "SELECT id FROM hours_entries WHERE site_id=?",
                (self.site_id[name],),
            ).fetchone()[0]
            for name in ("Alpha Yard2396", "Beta Yard2396")
        }
        conn.close()
        self.post(
            "/incidents/new",
            {
                "worker_employee_id": "E2396",
                "site_id": str(self.site_id["Alpha Yard2396"]),
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "location": "Yard",
                "description": "Cut2396",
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

    def january(self, site):
        return self.get(f"/reports?site={site}&start=2027-01-01&end=2027-01-31")

    def test_hours_moved_after_issue(self):
        alpha = self.site_id["Alpha Yard2396"]
        beta = self.site_id["Beta Yard2396"]
        self.assertIn("8000", self.january(alpha))
        self.assertIn("25.00", self.january(alpha))
        self.assertIn("4000", self.january(beta))
        self.assertIn("0.00", self.january(beta))
        company = self.january("all")
        self.assertIn("12000", company)
        self.assertIn("16.67", company)

        headers, _body = self.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        issued_url = headers["Location"]
        issued = self.get(issued_url)

        # Move 2000 hours Alpha -> Beta on the hours screen itself.
        self.post(f"/hours/{self.entry_id['Alpha Yard2396']}/edit", {"hours": "6000"})
        self.post(f"/hours/{self.entry_id['Beta Yard2396']}/edit", {"hours": "6000"})

        def sans_tokens(body):
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans_tokens(issued), sans_tokens(self.get(issued_url)))

        alpha_now = self.january(alpha)
        self.assertIn("6000", alpha_now)
        self.assertIn("33.33", alpha_now)
        self.assertIn("TRIR 25.00 issued, 33.33 now", alpha_now)
        beta_now = self.january(beta)
        self.assertIn("6000", beta_now)
        self.assertIn("0.00", beta_now)
        company_now = self.january("all")
        self.assertIn("12000", company_now)
        self.assertIn("16.67", company_now)

        corrections = self.get("/corrections")
        self.assertIn("8000 -&gt; 6000", corrections)
        self.assertIn("4000 -&gt; 6000", corrections)


if __name__ == "__main__":
    unittest.main()
