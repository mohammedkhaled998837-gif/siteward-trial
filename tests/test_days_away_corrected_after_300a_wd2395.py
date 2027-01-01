"""Days away corrected 5 -> 8 after the 300A was certified.

Hand calculation BEFORE running, today 2027-01-15:
2026, Alpha Yard2395, 40000 hours, one recordable case
2026-02-10 with 5 days away = column H, K total 5.
Certify 300A (average 20, hours 40000): CSV total_dafw_cases 1,
total_dafw_days 5. Doctor note then says 8 days: correct the
case days_away 5 -> 8 on the edit screen. Current 300 log and
300A face show 8; certified summary is stale naming
K 5 -> 8 (difference +3), ITA CSV refuses, case
still counted once. Re-certify with a reason: CSV carries 8.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DaysAwayCorrectedAfter300aWd2395Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Days Co2395",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla2395",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Alpha Yard2395",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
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
                        b"employment_type\nE2395,Worker2395,Carpenter,"
                        b"Alpha Yard2395,2025-01-01,employee\n"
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
                        b"Alpha Yard2395,2026-01-01,2026-12-31,40000\n"
                    ),
                )
            },
            ok200=True,
        )
        self.case_fields = {
            "worker_employee_id": "E2395",
            "site_id": "1",
            "incident_date": "2026-02-10",
            "learned_date": "2026-02-10",
            "location": "Yard2395",
            "description": "Fall2395",
            "body_part": "arm",
            "object_substance": "tool",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "5",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        self.post("/incidents/new", self.case_fields)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(
        self, path: str, fields: dict[str, str], files: Any = None, ok200: bool = False
    ) -> tuple[Any, str]:
        status, headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return headers, str(body)

    def get(self, path: str) -> str:
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:400]))
        return str(body)

    def certify(self, **extra: str) -> None:
        fields = {
            "annual_average_employees": "20",
            "total_hours_worked": "40000",
            "certified_by": "Marta Exec2395",
            "certified_title": "President",
            "certified_phone": "512-555-0100",
            "certified_date": "2027-01-15",
        }
        fields.update(extra)
        self.post("/forms/300a?site=1&year=2026", fields)

    def csv_row(self) -> dict[str, str]:
        return next(
            iter(
                csv.DictReader(io.StringIO(self.get("/ita/300a.csv?site=1&year=2026")))
            )
        )

    def test_days_away_corrected_after_certification(self) -> None:
        self.certify()
        row = self.csv_row()
        self.assertEqual(row["total_dafw_cases"], "1")
        self.assertEqual(row["total_dafw_days"], "5")

        conn = sqlite3.connect(self.db)
        case_id = conn.execute("SELECT id FROM incidents").fetchone()[0]
        conn.close()
        corrected = dict(self.case_fields, days_away="8")
        self.post(f"/incidents/{case_id}/edit", corrected)

        face = self.get("/forms/300a?site=1&year=2026")
        self.assertIn("Changed since certification", face)
        self.assertIn("K: 5 -&gt; 8", face)
        self.assertIn("Do not post or submit", face)
        refused = self.get("/ita/300a.csv?site=1&year=2026")
        self.assertIn("No file was produced", refused)
        form300 = self.get("/forms/300?site=1&year=2026")
        self.assertEqual(form300.count("Worker2395"), 1)

        self.certify(change_reason="Doctor note: 8 days away, not 5")
        face = self.get("/forms/300a?site=1&year=2026")
        self.assertNotIn("Changed since certification", face)
        row = self.csv_row()
        self.assertEqual(row["total_dafw_cases"], "1")
        self.assertEqual(row["total_dafw_days"], "8")


if __name__ == "__main__":
    unittest.main()
