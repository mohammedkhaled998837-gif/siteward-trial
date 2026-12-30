"""Owner-side money workday: hand calculation before the program.

January 2027, owner checking the contractor's two sites from an
empty database, screen only:
- North: 10 workers x 160 h = 1,600 h. South: 5 x 160 = 800 h.
  Total hours the owner is billed around: 2,400 h.
- North: one H case, 4 days away / 2 restricted.
  South: one J other-recordable case, no days.
- TRIR total = 2 x 200,000 / 2,400 = 166.67.
  DART total = 1 x 200,000 / 2,400 = 83.33.
- North TRIR = DART = 1 x 200,000 / 1,600 = 125.00.
  South TRIR = 1 x 200,000 / 800 = 250.00, DART = 0.00.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER_HEAD = (
    "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
    "employment_type,day_to_day_supervised\n"
)


def roster():
    rows = [ROSTER_HEAD]
    for i in range(1, 11):
        rows.append(
            f"N{i:02d},North Worker{i},Fitter,North4114,2027-01-04,"
            "2000-01-01,M,employee,yes\n"
        )
    for i in range(1, 6):
        rows.append(
            f"S{i:02d},South Worker{i},Fitter,South4114,2027-01-04,"
            "2000-01-01,F,employee,yes\n"
        )
    return "".join(rows)


def hours():
    rows = ["employee_id,site,period_start,period_end,hours_worked\n"]
    for i in range(1, 11):
        rows.append(f"N{i:02d},North4114,2027-01-04,2027-01-29,160\n")
    for i in range(1, 6):
        rows.append(f"S{i:02d},South4114,2027-01-04,2027-01-29,160\n")
    return "".join(rows)


def incident(worker, site_id, days_away, restriction):
    return {
        "worker_employee_id": worker,
        "employee_name": "",
        "site_id": site_id,
        "incident_date": "2027-01-12",
        "learned_date": "2027-01-12",
        "location": "Bay4114",
        "description": "owner day case",
        "case_type": "injury",
        "new_case": "1",
        "work_related": "1",
        "medical_beyond_first_aid": "1",
        "days_away": days_away,
        "restriction_days": restriction,
        "hire_date": "2027-01-04",
        "date_of_birth": "2000-01-01",
    }


class MoneydayOwner4114Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 1)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields=None, files=None):
        status, _h, body = self.c.post(path, fields or {}, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return body

    def site(self, name):
        self.post_ok(
            "/sites",
            {
                "name": name,
                "street_address": "1 Owner Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-04",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def test_owner_month_matches_hand_calculation(self):
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner4114 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Owner4114",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.site("North4114")
        self.site("South4114")
        self.post_ok(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster4114.csv", roster().encode())},
        )
        self.post_ok(
            "/import/hours",
            {"encoding": "utf-8"},
            files={"file": ("hours4114.csv", hours().encode())},
        )
        self.post_ok("/incidents/new", incident("N01", "1", "4", "2"))
        self.post_ok("/incidents/new", incident("S01", "2", "0", "0"))

        # Each number bound to its exact row: a swapped TRIR/DART or a
        # J case wrongly counted in DART cannot pass on a stray number.
        for site, total_hours, trir_cases, trir, dart_cases, dart in (
            ("all", 2400, 2, "166.67", 1, "83.33"),
            ("1", 1600, 1, "125.00", 1, "125.00"),
            ("2", 800, 1, "250.00", 0, "0.00"),
        ):
            status, _h, body = self.c.request(
                "GET",
                f"/reports?site={site}&start=2027-01-01&end=2027-01-31",
            )
            self.assertTrue(status.startswith("200"), status)
            self.assertIn(
                "<tr><th>Total hours worked (imported)</th>"
                f"<td>{total_hours}</td></tr>",
                body,
                site,
            )
            self.assertIn(
                "TRIR (H + I + J (forms-package worksheet)) = "
                f"{trir_cases} × 200,000 ÷ {total_hours}</th>"
                f"<td><b>{trir}</b></td>",
                body,
                site,
            )
            self.assertIn(
                "<tr><th>DART cases (days away / restriction / "
                f"transfer)</th><td>{dart_cases}</td></tr>",
                body,
                site,
            )
            self.assertIn(
                f"<tr><th>DART rate = {dart_cases} × 200,000 ÷ {total_hours}</th>\n"
                f"        <td><b>{dart}</b></td></tr>",
                body,
                site,
            )
