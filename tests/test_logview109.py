"""1904.31 log view (task 109, LEDGER SW-SUB-LOGVIEW).

Hand example (review 97): OWN1 employee, SA1 subcontractor supervised
day to day, SB1 subcontractor NOT supervised day to day, one recordable
case each. Main count = 3; log view (payroll employees + workers
supervised day to day, 1904.31) = 2, labelled separately, with an
explicit warning naming SB1's case. Correcting SB1 to supervised=yes
from the worker screen moves the log view to 3 and clears the warning.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

REPORT = "/reports?start=2027-03-01&end=2027-03-31&site=all"
MAIN3 = "Main recordable cases (all workers on site)</th><td>3</td>"
LOG2 = (
    "Log-view recordable cases (1904.31: payroll employees + "
    "workers supervised day to day)</th><td>2</td>"
)
LOG3 = (
    "Log-view recordable cases (1904.31: payroll employees + "
    "workers supervised day to day)</th><td>3</td>"
)


class LogView109(unittest.TestCase):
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
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type,day_to_day_supervised\n"
            "OWN1,Omar Own,Carpenter,Cedar Depot,2026-06-01,employee,yes\n"
            "SA1,Sami Steel,Welder,Cedar Depot,2026-06-01,subcontractor,yes\n"
            "SB1,Vera Volt,Electrician,Cedar Depot,2026-06-01,"
            "subcontractor,no\n"
        )
        st, _, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster.encode())},
        )
        self.assertIn("3 added", body, st)
        for emp, day, extra in [
            ("OWN1", "2027-03-05", {}),
            ("SA1", "2027-03-10", {"days_away": "4"}),
            ("SB1", "2027-03-15", {"restricted": "1", "restriction_days": "3"}),
        ]:
            fields = {
                "worker_employee_id": emp,
                "site_id": str(self.site),
                "incident_date": day,
                "learned_date": day,
                "location": "Bay 2",
                "description": f"Case {emp}",
                "body_part": "arm",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            }
            fields.update(extra)
            st, _, _ = self.c.post("/incidents/new", fields)
            self.assertEqual(st, "303 See Other", emp)

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def test_main3_log2_labelled_with_1904_31_warning(self):
        st, _, body = self.c.request("GET", REPORT)
        self.assertEqual(st, "200 OK")
        self.assertIn(MAIN3, body)
        self.assertIn(LOG2, body)
        self.assertIn("1904.31 warning", body)
        self.assertIn("SB1", body)
        self.assertIn("not supervised day to day", body)
        self.assertIn("recording employer", body)
        # The unsupervised case itself carries the warning; the
        # supervised subcontractor case does not.
        sb = self.sql("SELECT id FROM incidents WHERE worker_employee_id='SB1'")[0][0]
        sa = self.sql("SELECT id FROM incidents WHERE worker_employee_id='SA1'")[0][0]
        _, _, detail = self.c.request("GET", f"/incidents/{sb}")
        self.assertIn("1904.31 warning", detail)
        self.assertIn("not supervised day to day", detail)
        _, _, detail = self.c.request("GET", f"/incidents/{sa}")
        self.assertNotIn("1904.31 warning", detail)

    def test_correcting_supervision_moves_log_view_and_clears_warning(self):
        st, _, _ = self.c.post(
            "/workers/SB1",
            {
                "employee_id": "SB1",
                "full_name": "Vera Volt",
                "job_title": "Electrician",
                "site_id": str(self.site),
                "hire_date": "2026-06-01",
                "employment_type": "subcontractor",
                "day_to_day_supervised": "yes",
            },
        )
        self.assertEqual(st, "303 See Other")
        _, _, body = self.c.request("GET", REPORT)
        self.assertIn(MAIN3, body)
        self.assertIn(LOG3, body)
        self.assertNotIn("1904.31 warning", body)


if __name__ == "__main__":
    unittest.main()
