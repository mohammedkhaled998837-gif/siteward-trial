"""Case reclassified H -> J after the month was issued.

Hand calculation BEFORE running, today 2027-02-10:
January 2027, 8000 hours, one recordable case 2027-01-10 with
3 days away = column H. TRIR = 200000/8000 = 25.00, DART
cases 1, DART rate 25.00. Issue January. Then the doctor note
says no days away: correct days_away 3 -> 0 on the case edit
screen, medical beyond first aid stays, so column J.
Current January: cases 1, hours 8000, TRIR still 25.00, DART
cases 0, DART rate 0.00. Issued January byte-identical sans
form tokens.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CaseReclassifiedAfterIssueWd2390Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reclass Co2390",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2390",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2390",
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
                        b"employment_type\nE2390,Worker2390,Carpenter,"
                        b"Alpha Yard2390,2026-01-01,employee\n"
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
                        b"Alpha Yard2390,2027-01-01,2027-01-31,8000\n"
                    ),
                )
            },
            ok200=True,
        )
        self.post(
            "/incidents/new",
            {
                "worker_employee_id": "E2390",
                "site_id": "1",
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "location": "Yard2390",
                "description": "Cut2390",
                "body_part": "arm",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "3",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(
        self,
        path: str,
        fields: dict[str, str],
        files: Any = None,
        ok200: bool = False,
    ) -> tuple[Any, str]:
        status, headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return headers, str(body)

    def get(self, path: str) -> str:
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:400]))
        return str(body)

    def test_reclassify_after_issue(self) -> None:
        jan = "/reports?start=2027-01-01&end=2027-01-31"
        before = self.get(jan)
        self.assertIn("25.00", before)
        headers, _body = self.post(
            "/reports/issue",
            {"start": "2027-01-01", "end": "2027-01-31", "reason": ""},
        )
        issued_url = headers["Location"]
        issued = self.get(issued_url)
        self.assertIn("8000", issued)
        self.assertRegex(
            issued,
            r"DART cases \(H\+I\)</th><td>1</td>",
        )

        conn = sqlite3.connect(self.db)
        case_id = conn.execute("SELECT id FROM incidents").fetchone()[0]
        conn.close()
        self.post(
            f"/incidents/{case_id}/edit",
            {
                "worker_employee_id": "E2390",
                "site_id": "1",
                "incident_date": "2027-01-10",
                "learned_date": "2027-01-10",
                "location": "Yard2390",
                "description": "Cut2390",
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

        def sans_tokens(body: str) -> str:
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans_tokens(issued), sans_tokens(self.get(issued_url)))
        current = self.get(jan)
        self.assertIn("25.00", current)
        self.assertRegex(
            current,
            r"DART cases \(days away / restriction / transfer\)</th><td>0</td>",
        )
        self.assertIn("DART rate = 0", current)
        form300 = self.get("/forms/300?site=1&year=2027")
        self.assertIn("Worker2390", form300)


if __name__ == "__main__":
    unittest.main()
