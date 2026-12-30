"""Batch reversal must not discard a later screen correction.

Hand calc: roster batch 1 adds E2428 (Carpenter), roster batch 2
updates the job title to Foreman2428, then the edit screen corrects
it to Lead2428. Reversing batch 2 must refuse naming E2428 and
job_title and change nothing — restoring the pre-batch Carpenter
would silently discard the Lead2428 correction. Correcting back to
Foreman2428 on screen, the reversal succeeds and Carpenter returns.
Hours batch records 160h for Jan 2026; the entry is corrected to
152 on screen; reversing the hours batch must refuse naming the
entry and hours, keeping 152. Corrected back to 160, reversal
succeeds and no entries remain.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER1 = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "day_to_day_supervised\n"
    "E2428,Nadia2428,Carpenter,Riverside2428,2024-01-08,employee,no\n"
)
ROSTER2 = ROSTER1.replace("Carpenter", "Foreman2428")
HOURS = (
    "employee_id,site,period_start,period_end,hours_worked\n"
    "E2428,Riverside2428,2026-01-01,2026-01-31,160\n"
)
BASE = {
    "employee_id": "E2428",
    "full_name": "Nadia2428",
    "job_title": "Foreman2428",
    "site_id": "1",
    "hire_date": "2024-01-08",
    "employment_type": "employee",
    "day_to_day_supervised": "no",
}


class BatchReverseLaterCorrectionTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 6, 15)))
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
                "name": "Riverside2428",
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
            files={"file": (kind + ".csv", text.encode())},
        )

    def test_roster_reversal_refused_after_screen_correction(self):
        self.import_file("roster", ROSTER1)
        self.import_file("roster", ROSTER2)
        status, _h, _b = self.c.post("/workers/E2428", dict(BASE, job_title="Lead2428"))
        self.assertTrue(status.startswith("303"), status)

        _s, _h, body = self.c.post("/import/batch/2/reverse")
        self.assertIn("E2428", body)
        self.assertIn("job_title", body)
        self.assertIn("Nothing was reversed", body)
        self.assertEqual(self.sql("SELECT job_title FROM workers"), [("Lead2428",)])
        self.assertEqual(
            self.sql("SELECT reversed_date FROM applied_files WHERE id=2"),
            [("",)],
        )

        status, _h, _b = self.c.post("/workers/E2428", BASE)
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.c.post("/import/batch/2/reverse")
        self.assertIn("reversed", body)
        self.assertEqual(self.sql("SELECT job_title FROM workers"), [("Carpenter",)])

    def test_hours_reversal_refused_after_screen_correction(self):
        self.import_file("roster", ROSTER1)
        self.import_file("hours", HOURS)
        entry_id = self.sql("SELECT id FROM hours_entries")[0][0]
        status, _h, _b = self.c.post(f"/hours/{entry_id}/edit", {"hours": "152"})
        self.assertTrue(status.startswith("303"), status)

        _s, _h, body = self.c.post("/import/batch/2/reverse")
        self.assertIn("hours", body)
        self.assertIn("Nothing was reversed", body)
        self.assertEqual(self.sql("SELECT hours FROM hours_entries"), [("152",)])
        self.assertEqual(
            self.sql("SELECT reversed_date FROM applied_files WHERE id=2"),
            [("",)],
        )

        status, _h, _b = self.c.post(f"/hours/{entry_id}/edit", {"hours": "160"})
        self.assertTrue(status.startswith("303"), status)
        _s, _h, body = self.c.post("/import/batch/2/reverse")
        self.assertIn("reversed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM hours_entries"), [(0,)])


if __name__ == "__main__":
    unittest.main()
