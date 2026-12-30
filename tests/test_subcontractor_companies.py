"""Subcontractor company entity (task 108, LEDGER SW-SUB-NO-COMPANY).

Hand calc, March 2027, Cedar Depot:
  OWN1 employee      Cedar Builders 400h, 1 case J
  SA1  subcontractor SteelFix       200h, 1 case H
  SA2  subcontractor SteelFix       200h, 0 cases
  SB1  subcontractor VoltEdge       100h, 1 case I
SteelFix 400h/1 TRIR 500.00 DART 500.00; VoltEdge 100h/1 TRIR 2000.00
DART 2000.00; Cedar Builders 400h/1 TRIR 500.00 DART 0.00; all
subcontractors 500h/2 TRIR 800.00; main counted once 900h/3 TRIR
666.67 DART 444.44. Moving SB1 to SteelFix: SteelFix 500h/2 TRIR
800.00, VoltEdge 0h/0, main still 900h/3/666.67.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "company,day_to_day_supervised\n"
    "OWN1,Omar Own,Carpenter,Cedar Depot,2026-06-01,employee,"
    "Cedar Builders,yes\n"
    "SA1,Sami Steel,Welder,Cedar Depot,2026-06-01,subcontractor,"
    "SteelFix,yes\n"
    "SA2,Sara Steel,Fitter,Cedar Depot,2026-06-01,subcontractor,"
    "SteelFix,yes\n"
    "SB1,Vera Volt,Electrician,Cedar Depot,2026-06-01,subcontractor,"
    "VoltEdge,no\n"
)
HOURS = (
    "employee_id,site,period_start,period_end,hours_worked\n"
    "OWN1,Cedar Depot,2027-03-01,2027-03-31,400\n"
    "SA1,Cedar Depot,2027-03-01,2027-03-31,200\n"
    "SA2,Cedar Depot,2027-03-01,2027-03-31,200\n"
    "SB1,Cedar Depot,2027-03-01,2027-03-31,100\n"
)


class CompanyTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 3)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Cedar Builders",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Rana Adel",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Cedar Depot", opened_date="2027-01-01")
        )
        self.site = self.sql("SELECT id FROM sites WHERE name='Cedar Depot'")[0][0]

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def create_companies(self):
        for name, kind in (
            ("Cedar Builders", "own"),
            ("SteelFix", "subcontractor"),
            ("VoltEdge", "subcontractor"),
        ):
            status, _h, body = self.c.post(
                "/companies",
                {
                    "name": name,
                    "kind": kind,
                    "contact": name + " contact",
                    "scope": "site work",
                },
            )
            self.assertTrue(status.startswith("303"), (name, status, body))

    def company_id(self, name):
        return self.sql("SELECT id FROM companies WHERE name=?", (name,))[0][0]

    def import_file(self, kind, filename, text):
        return self.c.post(
            f"/import/{kind}",
            {"encoding": "utf-8"},
            files={"file": (filename, text.encode())},
        )

    def seed_month(self):
        self.create_companies()
        _s, _h, body = self.import_file("roster", "roster.csv", ROSTER)
        self.assertIn("4 added", body)
        _s, _h, body = self.import_file("hours", "hours.csv", HOURS)
        self.assertIn("4 row", body)
        for emp, day, desc, extra in (
            (
                "OWN1",
                "2027-03-05",
                "Laceration requiring sutures",
                {"medical_beyond_first_aid": "1"},
            ),
            (
                "SA1",
                "2027-03-10",
                "Fractured wrist, days away",
                {"days_away": "4", "medical_beyond_first_aid": "1"},
            ),
            (
                "SB1",
                "2027-03-15",
                "Back strain, restricted duty",
                {
                    "restricted": "1",
                    "restriction_days": "3",
                    "medical_beyond_first_aid": "1",
                },
            ),
        ):
            fields = {
                "worker_employee_id": emp,
                "site_id": str(self.site),
                "incident_date": day,
                "learned_date": day,
                "location": "Bay 2",
                "description": desc,
                "body_part": "arm",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
            }
            fields.update(extra)
            status, _h, body = self.c.post("/incidents/new", fields)
            self.assertTrue(status.startswith("303"), (emp, status, body))

    def test_company_screen_reports_owner_and_correction(self):
        self.seed_month()
        # Same hours file again: rejected, main denominator unchanged.
        _s, _h, body = self.import_file("hours", "hours.csv", HOURS)
        self.assertIn("already applied", body)
        self.assertEqual(
            self.sql("SELECT SUM(CAST(hours AS REAL)) FROM hours_entries"), [(900.0,)]
        )

        _s, _h, workers = self.c.request("GET", "/workers")
        for text in ("Company", "SteelFix", "VoltEdge", "Cedar Builders"):
            self.assertIn(text, workers)

        _s, _h, body = self.c.request(
            "GET", "/companies?start=2027-03-01&end=2027-03-31&site=all"
        )
        for text in (
            "SteelFix",
            "400",
            "500.00",
            "VoltEdge",
            "100",
            "2000.00",
            "Cedar Builders",
            "0.00",
            "All subcontractor companies",
            "800.00",
            "900",
            "666.67",
            "444.44",
            "counted once",
            "Sami Steel",
            "Vera Volt",
        ):
            self.assertIn(text, body)

        _s, _h, body = self.c.request(
            "GET", "/reports?start=2027-03-01&end=2027-03-31&site=all"
        )
        for text in (
            "By company",
            "SteelFix",
            "500.00",
            "VoltEdge",
            "2000.00",
            "800.00",
            "666.67",
            "444.44",
        ):
            self.assertIn(text, body)

        _s, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2027-03&site={self.site}"
        )
        for text in (
            "Subcontractor companies",
            "SteelFix",
            "500.00",
            "VoltEdge",
            "2000.00",
            "800.00",
            "666.67",
        ):
            self.assertIn(text, body)
        self.assertNotIn("Subcontractor companies</h2><p>Not recorded", body)
        _s, _h, csv_body = self.c.request(
            "GET", f"/reports/owner.csv?month=2027-03&site={self.site}"
        )
        self.assertIn("SteelFix", csv_body)
        self.assertIn("2000.00", csv_body)

        # Issue the owner report, then correct SB1's company: the
        # issued version stays frozen, the draft moves, main is once.
        status, headers, body = self.c.post(
            "/reports/owner/issue",
            {
                "month": "2027-03",
                "site": str(self.site),
                "issuer": "Rana Adel",
                "cutoff": "2027-04-03",
                "narrative_choice": "none",
                "narrative": "",
                "names_choice": "no",
                "reason": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        issued_id = headers["Location"].rsplit("/", 1)[1]
        steel = self.company_id("SteelFix")
        status, _h, body = self.c.post(
            "/workers/SB1",
            {
                "employee_id": "SB1",
                "full_name": "Vera Volt",
                "job_title": "Electrician",
                "site_id": str(self.site),
                "hire_date": "2026-06-01",
                "employment_type": "subcontractor",
                "company_id": str(steel),
                "day_to_day_supervised": "no",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        _s, _h, body = self.c.request(
            "GET", "/companies?start=2027-03-01&end=2027-03-31&site=all"
        )
        self.assertIn("800.00", body)  # SteelFix now 500h/2
        self.assertIn("666.67", body)  # main unchanged, once
        _s, _h, issued = self.c.request("GET", f"/reports/owner/issued/{issued_id}")
        self.assertIn("2000.00", issued)  # frozen as issued
        _s, _h, corrections = self.c.request("GET", "/corrections")
        self.assertIn("VoltEdge", corrections)
        self.assertIn("SteelFix", corrections)

        # A company name is not an employment type.
        _s, _h, body = self.c.post(
            "/workers/SB1",
            {
                "employee_id": "SB1",
                "full_name": "Vera Volt",
                "job_title": "Electrician",
                "site_id": str(self.site),
                "hire_date": "2026-06-01",
                "employment_type": "VoltEdge",
                "company_id": str(steel),
                "day_to_day_supervised": "no",
            },
        )
        self.assertIn("employment_type", body)
        self.assertEqual(
            self.sql("SELECT employment_type FROM workers WHERE employee_id='SB1'"),
            [("subcontractor",)],
        )

    def test_roster_company_errors_all_at_once_zero_imported(self):
        self.create_companies()
        bad = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type,company\n"
            "X1,Unknown Co,Hand,Cedar Depot,2026-06-01,subcontractor,"
            "GhostCo\n"
            "X2,Wrong Kind,Hand,Cedar Depot,2026-06-01,employee,SteelFix\n"
            "X3,Empty Co,Hand,Cedar Depot,2026-06-01,subcontractor,\n"
        )
        _s, _h, body = self.import_file("roster", "bad.csv", bad)
        self.assertIn("0 imported", body)
        for text in (
            "Line 2",
            "GhostCo",
            "Line 3",
            "SteelFix",
            "Line 4",
            "company is missing",
        ):
            self.assertIn(text, body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(0,)])

    def test_company_create_edit_end_reopen_and_duplicate(self):
        status, _h, body = self.c.post("/companies", {"name": "", "kind": ""})
        self.assertIn("name", body.lower())
        self.assertIn("kind", body.lower())
        self.create_companies()
        _s, _h, body = self.c.post(
            "/companies", {"name": "steelfix", "kind": "subcontractor", "contact": "x"}
        )
        self.assertIn("already", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM companies"), [(3,)])
        volt = self.company_id("VoltEdge")
        status, _h, body = self.c.post(
            f"/companies/{volt}/edit",
            {
                "name": "VoltEdge Ltd",
                "kind": "subcontractor",
                "contact": "Vera's boss",
                "scope": "electrical",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        _s, _h, body = self.c.request("GET", "/companies")
        self.assertIn("VoltEdge Ltd", body)
        # End the engagement with date + reason; record stays listed.
        _s, _h, body = self.c.post(
            f"/companies/{volt}/end", {"ended_date": "", "reason": ""}
        )
        self.assertIn("required", body.lower())
        status, _h, _b = self.c.post(
            f"/companies/{volt}/end",
            {"ended_date": "2027-03-31", "reason": "scope complete"},
        )
        self.assertTrue(status.startswith("303"))
        _s, _h, body = self.c.request("GET", "/companies")
        self.assertIn("ended 2027-03-31", body)
        self.assertIn("scope complete", body)
        status, _h, _b = self.c.post(
            f"/companies/{volt}/reopen", {"reason": "engagement extended"}
        )
        self.assertTrue(status.startswith("303"))
        _s, _h, corrections = self.c.request("GET", "/corrections")
        for text in ("VoltEdge Ltd", "scope complete", "engagement extended"):
            self.assertIn(text, corrections)

    def test_unassigned_hours_and_cases_reconcile_once(self):
        # No company column: worker has no company; the bucket is
        # named on the Companies screen and main still counts once.
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            "U1,Una Signed,Hand,Cedar Depot,2026-06-01,"
            "subcontractor\n"
        )
        _s, _h, body = self.import_file("roster", "r.csv", roster)
        self.assertIn("1 added", body)
        hours = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "U1,Cedar Depot,2027-03-01,2027-03-31,100\n"
        )
        self.import_file("hours", "h.csv", hours)
        status, _h, body = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "U1",
                "site_id": str(self.site),
                "incident_date": "2027-03-10",
                "learned_date": "2027-03-10",
                "location": "Bay 2",
                "description": "Cut requiring sutures",
                "body_part": "hand",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        _s, _h, body = self.c.request(
            "GET", "/companies?start=2027-03-01&end=2027-03-31&site=all"
        )
        self.assertIn("No company assigned", body)
        self.assertIn("2000.00", body)
        self.assertIn("counted once", body)
        # Assign from the Companies screen itself; bucket empties,
        # main total still counted once.
        self.c.post(
            "/companies",
            {
                "name": "SteelFix",
                "kind": "subcontractor",
                "contact": "x",
                "scope": "steel",
            },
        )
        steel = self.company_id("SteelFix")
        status, _h, body = self.c.post(
            f"/companies/{steel}/assign", {"employee_id": "U1"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        _s, _h, body = self.c.request(
            "GET", "/companies?start=2027-03-01&end=2027-03-31&site=all"
        )
        self.assertIn("SteelFix", body)
        self.assertNotIn("No company assigned", body)
        _s, headers, _b = self.c.request("GET", "/subcontractors")
        self.assertEqual(headers.get("Location"), "/companies")

    def test_roster_batch_reversal_restores_company(self):
        self.create_companies()
        self.import_file("roster", "roster.csv", ROSTER)
        moved = ROSTER.replace(
            "SA1,Sami Steel,Welder,Cedar Depot,2026-06-01,subcontractor,SteelFix,yes",
            "SA1,Sami Steel,Welder,Cedar Depot,2026-06-01,subcontractor,VoltEdge,yes",
        )
        _s, _h, body = self.import_file("roster", "moved.csv", moved)
        self.assertIn("1 updated", body)
        self.assertEqual(
            self.sql(
                "SELECT c.name FROM workers w JOIN companies c "
                "ON c.id=w.company_id WHERE w.employee_id='SA1'"
            ),
            [("VoltEdge",)],
        )
        batch = self.sql("SELECT MAX(id) FROM applied_files WHERE kind='roster'")[0][0]
        status, _h, _b = self.c.post(f"/import/batch/{batch}/reverse")
        self.assertEqual(status, "200 OK")
        self.assertEqual(
            self.sql(
                "SELECT c.name FROM workers w JOIN companies c "
                "ON c.id=w.company_id WHERE w.employee_id='SA1'"
            ),
            [("SteelFix",)],
        )


if __name__ == "__main__":
    unittest.main()
