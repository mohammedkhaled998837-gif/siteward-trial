"""Task 164 (review 153): annual report screen with quarters breakdown,
reconciliation against issued quarters, annual issue/freeze, and
reason-gated supersede like the quarter.

Hand calc: quarter hours 10000/20000/30000/40000 = 100000; cases
Q1=1(H) Q2=1(J) Q3=0 Q4=2(H+J) = 4, DART 2. Annual TRIR
4*200000/100000 = 8.00, DART rate 2*200000/100000 = 4.00 (quarter
TRIRs 20/10/0/10 average 10, never the annual rate). After a late
December case: 5 cases, TRIR 10.00; issued v1 stays 4 / 8.00.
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

SITE = {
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
}


def without_tokens(body: str) -> str:
    # Each fetch embeds fresh CSRF/submit tokens; the issued
    # page is frozen in every other byte, so normalize only those.
    return re.sub(
        r'(name="(?:csrf|submit)_token" value=")[0-9a-f]+(")', r"\g<1>TOKEN\g<2>", body
    )


class AnnualReportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        self.c.post(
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
        self.c.post("/sites", SITE)
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Carpenter,Annual Yard,"
            b"2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for i, (ps, pe, h) in enumerate(
            [
                ("2026-01-01", "2026-03-31", 10000),
                ("2026-04-01", "2026-06-30", 20000),
                ("2026-07-01", "2026-09-30", 30000),
                ("2026-10-01", "2026-12-31", 40000),
            ],
            1,
        ):
            data = (
                "site,period_start,period_end,hours_worked\n"
                f"Annual Yard,{ps},{pe},{h}\n"
            ).encode()
            _status, _h, body = self.c.post(
                "/import/hours",
                {"encoding": "utf-8"},
                files={"file": (f"hours-q{i}.csv", data)},
            )
            self.assertIn("Hours imported: 1 row(s)", body)
        conn = sqlite3.connect(self.db)
        self.site_id = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.close()
        self.case("2026-02-10", "Q1 fall", days_away="3")
        self.case("2026-05-10", "Q2 cut")
        self.case("2026-11-10", "Q4 fall", days_away="2")
        self.case("2026-12-10", "Q4 cut")

    def tearDown(self):
        os.unlink(self.db)

    def case(self, date, desc, **kw):
        fields = {
            "worker_employee_id": "E1",
            "site_id": str(self.site_id),
            "incident_date": date,
            "learned_date": date,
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
        status, headers, body = self.c.post("/incidents/new", fields)
        self.assertTrue(status.startswith("303"), (status, body))
        return headers["Location"]

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def issue_months_and_quarters(self):
        for m in range(1, 13):
            end = calendar.monthrange(2026, m)[1]
            status, _h, body = self.c.post(
                "/reports/issue",
                {
                    "start": f"2026-{m:02d}-01",
                    "end": f"2026-{m:02d}-{end}",
                    "reason": "",
                },
            )
            self.assertTrue(status.startswith("303"), (m, status, body))
        for q in (1, 2, 3, 4):
            status, _h, body = self.c.post(
                "/reports/quarter/issue",
                {"year": "2026", "quarter": str(q), "reason": ""},
            )
            self.assertTrue(status.startswith("303"), (q, status, body))

    def test_annual_screen_quarters_breakdown_hand_exact(self):
        status, _h, body = self.c.request("GET", "/reports/annual?year=2026")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Annual report", body)
        # Quarter rows and annual total, hand-exact rates.
        for text in (
            "Q1",
            "10000",
            "20.00",
            "Q2",
            "20000",
            "10.00",
            "Q3",
            "30000",
            "Q4",
            "40000",
            "100000",
            "8.00",
            "4.00",
            "Issue annual report",
        ):
            self.assertIn(text, body)
        # Annual is not the average of quarter TRIRs (10 != 8).
        self.assertIn("never averaged", body)
        # No issued quarters yet: named, not silently reconciled.
        self.assertIn("No issued quarterly report", body)

    def test_annual_issue_requires_issued_quarters(self):
        status, _h, body = self.c.post(
            "/reports/annual/issue", {"year": "2026", "reason": ""}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("No issued quarterly report", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='annual'"), [(0,)]
        )

    def test_annual_issue_freeze_and_reason_gated_supersede(self):
        self.issue_months_and_quarters()
        status, _h, body = self.c.request("GET", "/reports/annual?year=2026")
        self.assertIn("Reconciliation against issued quarters", body)
        self.assertIn("reconciles", body)

        status, headers, body = self.c.post(
            "/reports/annual/issue", {"year": "2026", "reason": ""}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        v1_url = headers["Location"]
        _s, _h, v1 = self.c.request("GET", v1_url)
        self.assertIn("Annual report", v1)
        self.assertIn("100000", v1)
        self.assertIn("8.00", v1)
        self.assertIn("version 1", v1)
        # Frozen quarters breakdown on the issued document.
        for text in ("Q1", "Q2", "Q3", "Q4"):
            self.assertIn(text, v1)

        # Correction after issue: live annual moves, v1 frozen.
        self.case("2026-12-20", "Late December correction case")
        _s, _h, v1_after = self.c.request("GET", v1_url)
        self.assertEqual(without_tokens(v1), without_tokens(v1_after))
        _s, _h, live = self.c.request("GET", "/reports/annual?year=2026")
        self.assertIn("10.00", live)  # 5*200000/100000
        self.assertIn("Late December correction case", live)

        # Re-issue without reason refused, nothing saved.
        status, _h, body = self.c.post(
            "/reports/annual/issue", {"year": "2026", "reason": ""}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("needs a written reason", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='annual'"), [(1,)]
        )

        # With reason: v2 supersedes v1, v1 preserved beside it.
        status, headers, body = self.c.post(
            "/reports/annual/issue",
            {"year": "2026", "reason": "late December case recorded"},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        _s, _h, v2 = self.c.request("GET", headers["Location"])
        self.assertIn("version 2", v2)
        self.assertIn("supersedes version 1", v2)
        self.assertIn("late December case recorded", v2)
        self.assertIn("10.00", v2)
        _s, _h, v1_still = self.c.request("GET", v1_url)
        self.assertEqual(without_tokens(v1), without_tokens(v1_still))
        self.assertEqual(
            self.sql(
                "SELECT kind, period_start, period_end, version "
                "FROM issued_reports WHERE kind='annual' ORDER BY version"
            ),
            [
                ("annual", "2026-01-01", "2026-12-31", 1),
                ("annual", "2026-01-01", "2026-12-31", 2),
            ],
        )


if __name__ == "__main__":
    unittest.main()
