"""A privacy-concern case is "Privacy Case" on Today too.

Hand calculation first (today 2027-04-15):
- Privacy case for Hidden2523 Person, classification undecided:
  it belongs in the undecided list, name masked.
- Privacy recordable case, incident 2027-04-01, learned
  2027-04-14: 13 calendar days, more than 7, so it belongs in
  the learned-late list, name masked.
- Overdue action due 2027-04-10 linked to that case: its source
  line names the case, name masked.
- Plain undecided case for Shown2523 Person: name shown.
So "Hidden2523" appears nowhere on Today, "Privacy Case"
appears in all three places, and "Shown2523 Person" appears.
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
    "E2523A,Hidden2523 Person,Fitter,Site2523,2027-01-04,employee\n"
    "E2523B,Shown2523 Person,Welder,Site2523,2027-01-04,employee\n"
)


class DashboardPrivacy2523Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co2523",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Site2523",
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
            "worker_employee_id": "E2523A",
            "site_id": "1",
            "incident_date": "2027-04-01",
            "learned_date": "2027-04-01",
            "location": "Bay2523",
            "description": "case2523",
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

    def test_privacy_name_masked_everywhere_on_today(self):
        self.incident(undecided="1", privacy_case="1", description="undecided2523")
        self.incident(
            privacy_case="1",
            learned_date="2027-04-14",
            description="late2523",
        )
        self.incident(
            worker_employee_id="E2523B",
            undecided="1",
            description="plain2523",
        )
        late_id = self.sql("SELECT id FROM incidents WHERE description='late2523'")[0][
            0
        ]
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "site_id": "1",
                "title": "Fix2523",
                "owner": "Owner2523",
                "due_date": "2027-04-10",
                "incident_id": str(late_id),
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        _s, _h, today = self.c.request("GET", "/")
        self.assertNotIn("Hidden2523", today)
        self.assertGreaterEqual(today.count("Privacy Case"), 3)
        self.assertIn("Shown2523 Person", today)
        self.assertIn("Fix2523", today)


if __name__ == "__main__":
    unittest.main()
