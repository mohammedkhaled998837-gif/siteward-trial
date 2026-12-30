"""Reversing a roster batch must not orphan later records.

Hand calc: roster batch #1 adds E2075. Later records name E2075:
1 hours row (160h), 1 live injury case, 1 training record and
1 permit. Reversing batch #1 must refuse naming all four counts
and change nothing. Once the dependents are gone (hours batch
reversed, case withdrawn, training/permit rows removed here by
direct delete to stand for their own undo paths), the same
reversal succeeds and the worker is removed.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type\n"
    "E2075,Nadia2075,Carpenter,Riverside2075,2024-01-08,employee\n"
)
HOURS = (
    "employee_id,site,period_start,period_end,hours_worked\n"
    "E2075,Riverside2075,2026-01-01,2026-01-31,160\n"
)


class BatchReverseGuardTests(unittest.TestCase):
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
                "name": "Riverside2075",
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

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.commit()
        conn.close()
        return rows

    def import_file(self, kind, text):
        return self.c.post(
            f"/import/{kind}",
            {"encoding": "utf-8"},
            files={"file": (f"{kind}.csv", text.encode())},
        )

    def test_roster_reversal_refused_while_dependents_name_worker(self):
        self.import_file("roster", ROSTER)
        self.import_file("hours", HOURS)
        status, _h, _b = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "E2075",
                "site_id": "1",
                "incident_date": "2026-02-03",
                "location": "Level 3",
                "description": "Sprained ankle2075",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "5",
                "restricted": "1",
                "restriction_days": "3",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.sql(
            "INSERT INTO training_records(record_id,worker_id,topic,"
            "standard,training_date,expiry_kind) VALUES"
            "('T2075','E2075','Fall','1926.503','2026-01-10','trigger')"
        )
        self.sql(
            "INSERT INTO permits(permit_id,type,site,starts_at,ends_at,"
            "workers) VALUES('P2075','hot_work','Riverside2075',"
            "'2026-02-01T08:00','2026-02-01T16:00','E2075')"
        )

        _s, _h, body = self.c.post("/import/batch/1/reverse")
        for named in (
            "E2075",
            "1 hours row(s)",
            "1 injury case(s)",
            "1 training record(s)",
            "1 permit(s)",
            "Nothing was reversed",
        ):
            self.assertIn(named, body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(1,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM incidents"), [(1,)])
        self.assertEqual(
            self.sql("SELECT reversed_date FROM applied_files WHERE id=1"),
            [("",)],
        )

        # Dependents removed through their own undo paths: hours
        # batch reversed, case withdrawn; training/permit deleted
        # directly here to stand for their correction screens.
        self.c.post("/import/batch/2/reverse")
        self.c.post("/incidents/1/withdraw", {"reason": "entered twice2075"})
        self.sql("DELETE FROM training_records WHERE record_id='T2075'")
        self.sql("DELETE FROM permits WHERE permit_id='P2075'")
        _s, _h, body = self.c.post("/import/batch/1/reverse")
        self.assertIn("Batch #1 reversed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(0,)])


if __name__ == "__main__":
    unittest.main()
