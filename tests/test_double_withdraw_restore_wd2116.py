"""Second incident withdraw/restore is refused by name (wd2096 defect 1).

Hand expectation, written before the fix: withdraw case 1 with reason
"first reason" -> withdrawn=1, reason stands, exactly one "withdrawn"
audit event. A second withdraw with "second reason" is refused naming
the case as already withdrawn and the first reason; the stored reason
stays "first reason" and the audit count stays 1. Restore once ->
withdrawn=0, one "restored" audit event. A second restore is refused
naming the case as not withdrawn; withdrawn stays 0 and the restored
audit count stays 1. A fresh withdraw after a real restore still works.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E001,Omar Hassan,Carpenter,Riverside Tower,2024-01-08,employee\n"
)


class DoubleWithdrawRestoreTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 River Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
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
        status, _headers, _b = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "E001",
                "site_id": "1",
                "incident_date": "2026-02-03",
                "location": "Level 3",
                "description": "Sprained ankle",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "5",
                "restricted": "1",
                "restriction_days": "3",
            },
        )
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def audit_count(self, event):
        return self.sql(
            "SELECT COUNT(*) FROM audit_log WHERE entity='incident' "
            "AND entity_id='1' AND event=?",
            (event,),
        )[0][0]

    def test_second_withdraw_and_restore_refused(self):
        status, _h, _b = self.c.post(
            "/incidents/1/withdraw", {"reason": "first reason"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT withdrawn, withdraw_reason FROM incidents"),
            [(1, "first reason")],
        )
        self.assertEqual(self.audit_count("withdrawn"), 1)

        status, _h, body = self.c.post(
            "/incidents/1/withdraw", {"reason": "second reason"}
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already withdrawn", body)
        self.assertIn("first reason", body)
        self.assertEqual(
            self.sql("SELECT withdrawn, withdraw_reason FROM incidents"),
            [(1, "first reason")],
        )
        self.assertEqual(self.audit_count("withdrawn"), 1)

        status, _h, _b = self.c.post("/incidents/1/restore")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(0,)])
        self.assertEqual(self.audit_count("restored"), 1)

        status, _h, body = self.c.post("/incidents/1/restore")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("not withdrawn", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(0,)])
        self.assertEqual(self.audit_count("restored"), 1)

        # A fresh withdraw after a real restore still works.
        status, _h, _b = self.c.post(
            "/incidents/1/withdraw", {"reason": "withdrawn again"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT withdrawn, withdraw_reason FROM incidents"),
            [(1, "withdrawn again")],
        )
        self.assertEqual(self.audit_count("withdrawn"), 2)


if __name__ == "__main__":
    unittest.main()
