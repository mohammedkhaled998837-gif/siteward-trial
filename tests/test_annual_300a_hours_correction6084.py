"""QUEUE 16: annual/300A corrected after issue.

Hand calc first: 2026 quarter hours 10000 x 4 = 40000. Cases:
Feb H (K3 L2), May J, Nov I (L4), Dec J, so G0 H1 I1 J2,
total 4, DART 2, K3, L6, M1 4. Annual TRIR 4*200000/40000
= 20.00, DART rate 2*200000/40000 = 10.00. Issue months,
quarters and annual v1, certify 300A (average 20, hours 40000).
Correction after issue: Q4 hours entry 10000 -> 20000 on the
Hours screen. Current annual: 50000 hours, TRIR 16.00, DART
8.00, difference +10000 named; issued v1 frozen 40000/20.00.
Imported hours on the 300A log are now 50000, so the certified
summary is stale (imported_hours 40000 -> 50000 named), the face
says do not post/submit, and both ITA 300A CSVs refuse with no
file until re-certified with the corrected hours and a reason.
"""

import calendar
import csv
import io
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Annual300aHoursCorrection6084Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        self.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Annual Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post(
            "/sites",
            {
                "name": "Annual Yard",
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
                        b"employment_type\nE1,Worker One,Carpenter,Annual Yard,"
                        b"2025-01-01,employee\n"
                    ),
                )
            },
            ok200=True,
        )
        for i, (start, end) in enumerate(
            [
                ("2026-01-01", "2026-03-31"),
                ("2026-04-01", "2026-06-30"),
                ("2026-07-01", "2026-09-30"),
                ("2026-10-01", "2026-12-31"),
            ],
            1,
        ):
            self.post(
                "/import/hours",
                {"encoding": "utf-8"},
                files={
                    "file": (
                        f"hours-q{i}.csv",
                        (
                            "site,period_start,period_end,hours_worked\n"
                            f"Annual Yard,{start},{end},10000\n"
                        ).encode(),
                    )
                },
                ok200=True,
            )
        conn = sqlite3.connect(self.db)
        self.site_id = conn.execute("SELECT id FROM sites").fetchone()[0]
        self.q4_hours_id = conn.execute(
            "SELECT id FROM hours_entries WHERE period_start='2026-10-01'"
        ).fetchone()[0]
        conn.close()
        self.case("2026-02-10", "Feb fall", days_away="3", restriction_days="2")
        self.case("2026-05-10", "May cut")
        self.case("2026-11-10", "Nov strain", restriction_days="4")
        self.case("2026-12-10", "Dec cut")

    def tearDown(self):
        os.unlink(self.db)

    def post(self, path, fields, files=None, ok200=False):
        status, headers, body = self.c.post(path, fields, files=files)
        allowed = ("303", "200") if ok200 else ("303",)
        self.assertTrue(status.startswith(allowed), (path, status, body[:400]))
        return headers, body

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return body

    def case(self, day, desc, **kw):
        fields = {
            "worker_employee_id": "E1",
            "site_id": str(self.site_id),
            "incident_date": day,
            "learned_date": day,
            "location": "Yard",
            "description": desc,
            "body_part": "arm",
            "object_substance": "tool",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        fields.update(kw)
        self.post("/incidents/new", fields)

    def certify(self, hours, **extra):
        fields = {
            "annual_average_employees": "20",
            "total_hours_worked": hours,
            "certified_by": "Marta Exec",
            "certified_title": "President",
            "certified_phone": "512-555-0100",
            "certified_date": "2027-01-15",
        }
        fields.update(extra)
        self.post(f"/forms/300a?site={self.site_id}&year=2026", fields)

    def test_hours_correction_after_issue_marks_300a_stale(self):
        for month in range(1, 13):
            end = calendar.monthrange(2026, month)[1]
            self.post(
                "/reports/issue",
                {
                    "start": f"2026-{month:02d}-01",
                    "end": f"2026-{month:02d}-{end}",
                    "reason": "",
                },
            )
        for quarter in (1, 2, 3, 4):
            self.post(
                "/reports/quarter/issue",
                {"year": "2026", "quarter": str(quarter), "reason": ""},
            )
        headers, _body = self.post(
            "/reports/annual/issue", {"year": "2026", "reason": ""}
        )
        v1_url = headers["Location"]
        v1 = self.get(v1_url)
        for text in ("40000", "20.00", "10.00", "version 1"):
            self.assertIn(text, v1)

        self.certify("40000")
        face = self.get(f"/forms/300a?site={self.site_id}&year=2026")
        self.assertIn("Certified by Marta Exec", face)
        row = next(
            iter(
                csv.DictReader(
                    io.StringIO(
                        self.get(f"/ita/300a.csv?site={self.site_id}&year=2026")
                    )
                )
            )
        )
        self.assertEqual(row["total_hours_worked"], "40000")
        self.assertEqual(row["total_dafw_cases"], "1")
        self.assertEqual(row["total_djtr_cases"], "1")
        self.assertEqual(row["total_other_cases"], "2")
        self.assertEqual(row["total_dafw_days"], "3")
        self.assertEqual(row["total_djtr_days"], "6")

        # Correction after issue, from the Hours screen itself.
        self.post(f"/hours/{self.q4_hours_id}/edit", {"hours": "20000"})

        def sans_tokens(body):
            return re.sub(
                r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+',
                r"\g<1>TOKEN",
                body,
            )

        self.assertEqual(sans_tokens(v1), sans_tokens(self.get(v1_url)))
        live = self.get("/reports/annual?year=2026")
        for text in ("50000", "16.00", "8.00", "+10000"):
            self.assertIn(text, live)

        face = self.get(f"/forms/300a?site={self.site_id}&year=2026")
        self.assertIn("Changed since certification", face)
        self.assertIn("imported_hours: 40000 -&gt; 50000", face)
        self.assertIn("Do not post or submit", face)
        for path in (
            f"/ita/300a.csv?site={self.site_id}&year=2026",
            "/ita/300a-all.csv?year=2026",
        ):
            body = self.get(path)
            self.assertIn("No file was produced", body, path)
            self.assertIn("imported_hours: 40000 -&gt; 50000", body, path)
            self.assertFalse(body.startswith("establishment_name,"), path)

        # Re-certifying with the corrected hours and a reason
        # clears the stale state; the CSV carries 50000 exactly.
        self.certify("50000", change_reason="Q4 hours corrected after certification")
        face = self.get(f"/forms/300a?site={self.site_id}&year=2026")
        self.assertNotIn("Changed since certification", face)
        row = next(
            iter(
                csv.DictReader(
                    io.StringIO(
                        self.get(f"/ita/300a.csv?site={self.site_id}&year=2026")
                    )
                )
            )
        )
        self.assertEqual(row["total_hours_worked"], "50000")
        self.assertEqual(row["change_reason"], "Q4 hours corrected after certification")


if __name__ == "__main__":
    unittest.main()
