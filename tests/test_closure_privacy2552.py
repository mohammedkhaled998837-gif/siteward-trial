"""A privacy-concern case is "Privacy Case" at site closure too.

Hand calculation first (today 2027-04-15, closure 2027-04-15):
- Privacy undecided case, learned 2027-04-10: blocks closure,
  named in the undecided error and the form's undecided list.
- Privacy recordable inpatient case, learned 2027-04-14: 1 day
  before closure, inside the 7-calendar-day entry window and
  the severe-event window, so both refusal errors and the
  form's entry-owner line name it.
- Plain undecided case for Shown2552 Person: name shown.
So a refused close shows "Hidden2552" nowhere, "Privacy Case"
in the form lines, the undecided list and all three errors,
"Shown2552 Person" still appears, and the site stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E2552A,Hidden2552 Person,Fitter,Site2552,2027-01-04,employee\n"
    "E2552B,Shown2552 Person,Welder,Site2552,2027-01-04,employee\n"
)


class ClosurePrivacy2552Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2552",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Site2552",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def incident(self, **over):
        fields = {
            "worker_employee_id": "E2552A",
            "site_id": "1",
            "incident_date": "2027-04-10",
            "learned_date": "2027-04-10",
            "location": "Bay2552",
            "description": "case2552",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "medical_beyond_first_aid": "1",
            "days_away": "2",
            "restriction_days": "1",
        }
        fields.update(over)
        status, _h, body = self.c.post("/incidents/new", fields)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def test_privacy_name_masked_on_closure_refusal_and_form(self):
        self.incident(undecided="1", privacy_case="1", description="undecided2552")
        self.incident(
            privacy_case="1",
            inpatient="1",
            incident_date="2027-04-14",
            learned_date="2027-04-14",
            description="severe2552",
        )
        self.incident(
            worker_employee_id="E2552B",
            undecided="1",
            description="plain2552",
        )
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-04-15", "closure_reason": "done2552"},
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Nothing was saved", body)
        self.assertNotIn("Hidden2552", body)
        self.assertGreaterEqual(body.count("Privacy Case"), 5)
        self.assertIn("Shown2552 Person", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
