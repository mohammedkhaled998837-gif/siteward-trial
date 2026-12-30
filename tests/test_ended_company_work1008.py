"""New work must not be assigned to a company whose engagement
has ended, whichever screen or import names its worker.

A worker hired before the engagement ended keeps their historical
records, but hours, training, an injury case or a permit dated
after the company ended would put work on a company that is no
longer engaged — inflating its hours denominator and its case
counts in the subcontractor section. Each is refused by name
(company and ended date) and nothing is saved. Ending a company
before records it already has is likewise refused naming them,
so the ended date can never rewrite history by itself.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,"
    "date_of_birth,sex,employment_type,"
    "day_to_day_supervised,company\n"
)
HOURS = "employee_id,site,period_start,period_end,hours_worked\n"
TRAINING = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,"
    "expiry_or_review_date,trigger_event,trigger_date,"
    "evidence\n"
)


class EndedCompanyWork1008Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 11, 1)))
        self.c.request("GET", "/")
        status, _h, body = self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Main1008 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina1008",
                "safety_manager_since": "2046-01-01",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Quay1008",
                "opened_date": "2046-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.site_id = self.sql("SELECT id FROM sites WHERE name='Quay1008'")[0][0]
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "Sub1008",
                "kind": "subcontractor",
                "contact": "",
                "scope": "steel1008",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body))
        self.cid = self.sql("SELECT id FROM companies WHERE name='Sub1008'")[0][0]
        status, _h, body = self.c.post(
            "/companies",
            {"name": "Main1008", "kind": "own", "contact": "", "scope": "own1008"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body))
        _s, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "roster1008.csv",
                    (
                        ROSTER + "W1008-01,Worker1008,Welder,Quay1008,2046-01-15,"
                        "2001-07-08,M,subcontractor,yes,Sub1008\n"
                    ).encode(),
                )
            },
        )
        self.assertEqual(
            self.sql("SELECT company_id FROM workers WHERE employee_id='W1008-01'"),
            [(self.cid,)],
            body,
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, args=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, args).fetchall()
        conn.close()
        return rows

    def end_company(self, ended="2046-02-01"):
        return self.c.post(
            f"/companies/{self.cid}/end", {"ended_date": ended, "reason": "done1008"}
        )

    def import_hours(self, start, end):
        return self.c.post(
            "/import/hours",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "hours1008.csv",
                    (HOURS + f"W1008-01,Quay1008,{start},{end},40\n").encode(),
                )
            },
        )

    def test_hours_after_company_ended_refused(self):
        self.end_company()
        _s, _h, body = self.import_hours("2046-06-01", "2046-06-28")
        self.assertIn("0 imported", body)
        self.assertIn("Sub1008", body)
        self.assertIn("2046-02-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])
        # Historical hours before the end still record.
        _s, _h, body = self.import_hours("2046-01-15", "2046-01-31")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(1,)], body)

    def test_training_after_company_ended_refused(self):
        self.end_company()
        row = (
            "T1008-1,W1008-01,fall1008,company1008,2046-06-01,"
            "Dina1008,owner_review,2047-06-01,,,card1008\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("training1008.csv", (TRAINING + row).encode())},
        )
        self.assertIn("0 imported", body)
        self.assertIn("Sub1008", body)
        self.assertIn("2046-02-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(0,)])
        row = (
            "T1008-2,W1008-01,fall1008,company1008,2046-01-20,"
            "Dina1008,owner_review,2047-01-20,,,card1008\n"
        )
        _s, _h, body = self.c.post(
            "/training/import",
            {"encoding": "utf-8"},
            files={"file": ("training1008.csv", (TRAINING + row).encode())},
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM training_records"), [(1,)], body
        )

    def test_incident_after_company_ended_refused(self):
        self.end_company()
        status, _h, body = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "W1008-01",
                "employee_name": "Worker1008",
                "site_id": str(self.site_id),
                "incident_date": "2046-06-01",
                "learned_date": "2046-06-01",
                "description": "Cut1008",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Sub1008", body)
        self.assertIn("2046-02-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(0,)])

    def test_permit_naming_ended_company_worker_refused(self):
        self.end_company()
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": "P1008-1",
                "type": "hot_work",
                "site": "Quay1008",
                "location": "Bay1008",
                "company_id": "Main1008",
                "issued_by": "Dina1008",
                "starts_at": "2046-06-02T08:00",
                "ends_at": "2046-06-02T16:00",
                "workers": "W1008-01",
                "controls": "watch1008",
                "work_ended_at": "",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Sub1008", body)
        self.assertIn("2046-02-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(0,)])

    def test_ending_before_existing_records_refused(self):
        _s, _h, body = self.import_hours("2046-06-01", "2046-06-28")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(1,)], body)
        _s, _h, body = self.end_company("2046-02-01")
        self.assertIn("Sub1008", body)
        self.assertIn("2046-06-28", body)
        self.assertEqual(
            self.sql("SELECT ended_date FROM companies WHERE id=?", (self.cid,)),
            [("",)],
        )


if __name__ == "__main__":
    unittest.main()
