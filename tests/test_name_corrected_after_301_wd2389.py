"""QUEUE job16: worker name corrected after the month was issued.

Hand calculation BEFORE running. Today 2027-02-10.
January 2027, Alpha Yard2389: 8000 hours, one recordable case on
2027-01-10 for E2389 recorded as "Sara Nasser2389" (wrong spelling).
TRIR = 1 x 200000 / 8000 = 25.00; cases 1, hours 8000.
Issue January, then correct the worker's name to "Sara Naser2389"
on the worker screen. Current case log and Form 301 must name
Sara Naser2389; the issued January copy stays byte-identical
(sans form tokens) naming Sara Nasser2389; counts unchanged.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class NameCorrectedAfter301Wd2389Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Name Co2389",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2389",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2389",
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
                        b"employment_type\nE2389,Sara Nasser2389,Carpenter,"
                        b"Alpha Yard2389,2026-01-01,employee\n"
                    ),
                )
            },
            ok200=True,
        )
        self.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours.csv",
                    (
                        b"site,period_start,period_end,hours_worked\n"
                        b"Alpha Yard2389,2027-01-01,2027-01-31,8000\n"
                    ),
                )
            },
            ok200=True,
        )
        conn = sqlite3.connect(self.db)
        self.site_id = conn.execute(
            "SELECT id FROM sites WHERE name='Alpha Yard2389'"
        ).fetchone()[0]
        conn.close()
        self.post(
            "/incidents/new",
            {
                "worker_employee_id": "E2389",
                "site_id": str(self.site_id),
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "location": "Yard",
                "description": "Cut2389",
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

    def tearDown(self) -> None:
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

    def test_name_corrected_current_log_issued_frozen(self) -> None:
        form301 = self.get("/incidents/1/301")
        self.assertIn("Sara Nasser2389", form301)

        headers, _body = self.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        issued_url = headers["Location"]
        issued = self.get(issued_url)
        self.assertIn("8000", issued)
        self.assertIn("25.00", issued)

        # Correct the spelling on the worker screen itself.
        self.post(
            "/workers/E2389",
            {
                "employee_id": "E2389",
                "full_name": "Sara Naser2389",
                "job_title": "Carpenter",
                "site_id": str(self.site_id),
                "hire_date": "2026-01-01",
                "employment_type": "employee",
                "company_id": "",
                "date_of_birth": "",
                "sex": "",
                "address": "",
                "day_to_day_supervised": "",
            },
        )

        def sans_tokens(body: str) -> str:
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans_tokens(issued), sans_tokens(self.get(issued_url)))

        current301 = self.get("/incidents/1/301")
        self.assertIn("Sara Naser2389", current301)
        self.assertNotIn("Sara Nasser2389", current301)
        case = self.get("/incidents/1")
        self.assertIn("Sara Naser2389", case)

        quarter = self.get("/reports/quarter?year=2027&quarter=1")
        self.assertIn("8000", quarter)
        self.assertIn("25.00", quarter)


if __name__ == "__main__":
    unittest.main()
