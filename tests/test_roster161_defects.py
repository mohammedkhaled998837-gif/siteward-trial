"""Task 161: roster defects from review 145 (SW-ROSTER-TYPE-CASE,
SW-ROSTER-SLASH-ID), fixed test-first.

Hand example: roster rows 'Employee' (supervised=no) and
'SUBCONTRACTOR' must be stored canonical lowercase, so the payroll
employee's recordable case is main=1 and log-view=1 with no 1904.31
warning. A worker whose employee_id contains a slash (R161/13) must
open, be corrected, and be deleted from the workers screen.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.importing import parse_roster
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "day_to_day_supervised\n"
    "R161/13,Payroll Person,Carpenter,Cedar Depot,2026-06-01,Employee,no\n"
    "R161/14,Sub Person,Welder,Cedar Depot,2026-06-01,SUBCONTRACTOR,yes\n"
)


class Roster161Defects(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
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
        st, _, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.assertIn("2 added", body, st)

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def test_parse_roster_canonical_lowercase_type(self):
        rows, errors, _d = parse_roster(
            ROSTER, site_names={"Cedar Depot"}, slash_format="DMY"
        )
        self.assertEqual(errors, [])
        self.assertEqual(
            [r["employment_type"] for r in rows], ["employee", "subcontractor"]
        )

    def test_stored_canonical_and_log_view_counts_payroll_employee(self):
        self.assertEqual(
            self.sql(
                "SELECT employee_id, employment_type FROM workers ORDER BY employee_id"
            ),
            [("R161/13", "employee"), ("R161/14", "subcontractor")],
        )
        st, _, _ = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "R161/13",
                "site_id": str(self.site),
                "incident_date": "2027-03-05",
                "learned_date": "2027-03-05",
                "location": "Bay 2",
                "description": "Case R161/13",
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
        self.assertEqual(st, "303 See Other")
        st, _, body = self.c.request(
            "GET", "/reports?start=2027-03-01&end=2027-03-31&site=all"
        )
        self.assertEqual(st, "200 OK")
        self.assertIn(
            "Main recordable cases (all workers on site)</th><td>1</td>", body
        )
        self.assertIn(
            "Log-view recordable cases (1904.31: payroll "
            "employees + workers supervised day to day)</th>"
            "<td>1</td>",
            body,
        )
        self.assertNotIn("1904.31 warning", body)

    def test_slash_id_opens_corrects_and_deletes_from_screen(self):
        _st, _, body = self.c.request("GET", "/workers")
        self.assertIn("href='/workers/R161%2F13'", body)
        self.assertIn("href='/workers/R161%2F14'", body)
        # Encoded form (raw PATH_INFO) and the slash form a WSGI server
        # hands the app after unquoting %2F both open the worker.
        for path in ("/workers/R161%2F13", "/workers/R161/13"):
            st, _, body = self.c.request("GET", path)
            self.assertEqual(st, "200 OK", path)
            self.assertIn("Edit worker R161/13", body)
            self.assertIn("action='/workers/R161%2F13/delete'", body)
        # Correction from the screen, keeping the slash ID.
        st, _, _ = self.c.post(
            "/workers/R161%2F13",
            {
                "employee_id": "R161/13",
                "full_name": "Payroll Person Fixed",
                "job_title": "Carpenter",
                "site_id": str(self.site),
                "hire_date": "2026-06-01",
                "employment_type": "employee",
                "day_to_day_supervised": "no",
            },
        )
        self.assertEqual(st, "303 See Other")
        self.assertEqual(
            self.sql("SELECT full_name FROM workers WHERE employee_id='R161/13'"),
            [("Payroll Person Fixed",)],
        )
        # Delete from the screen via the encoded delete action.
        st, _, _ = self.c.post("/workers/R161%2F14/delete")
        self.assertEqual(st, "303 See Other")
        self.assertEqual(self.sql("SELECT employee_id FROM workers"), [("R161/13",)])


if __name__ == "__main__":
    unittest.main()
