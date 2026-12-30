"""Worker edit form refuses control characters by name.

Roster import refuses a control character (Unicode category Cc)
in employee_id, full_name, job_title and address, and the edit
screen enforces the same length caps — but a pasted binary column
shift could still store NUL/escape bytes through the edit door
into the name printed on the log and the ID other records match
by. The edit is refused naming the field and the character code,
saving nothing; tab stays allowed and ordinary text records.

A clean Arabic worker name records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ROSTER = (
    "employee_id,full_name,job_title,site,hire_date,employment_type,"
    "day_to_day_supervised\n"
    "W2290,Worker Person,Carpenter,Yard,2028-01-10,employee,no\n"
)

BASE = {
    "employee_id": "W2290",
    "full_name": "Worker Person",
    "job_title": "Carpenter",
    "site_id": "1",
    "hire_date": "2028-01-10",
    "employment_type": "employee",
    "date_of_birth": "1990-05-01",
    "sex": "F",
    "address": "1 Home St",
    "day_to_day_supervised": "no",
}


class WorkerEditControlCharTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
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
                "name": "Yard",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", ROSTER.encode())},
        )
        self.assertIn("1 added", body, status)

    def tearDown(self):
        os.unlink(self.db)

    def worker(self):
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT employee_id, full_name, job_title, address FROM workers"
        ).fetchall()
        conn.close()
        return row

    def test_control_chars_refused_by_name_nothing_saved(self):
        before = self.worker()
        for over, field, code in (
            ({"full_name": "Worker\x00x"}, "Full name", "U+0000"),
            ({"job_title": "Carpenter\x07x"}, "Job title", "U+0007"),
            ({"address": "1 Home\x1bx"}, "Address", "U+001B"),
            ({"employee_id": "W2290\x7f"}, "Employee ID", "U+007F"),
            # Whitespace control characters must be refused as
            # typed, not compressed to a space by ID
            # canonicalisation and saved under a changed ID.
            ({"employee_id": "W\x0c2290"}, "Employee ID", "U+000C"),
        ):
            status, _h, body = self.c.post("/workers/W2290", dict(BASE, **over))
            self.assertFalse(status.startswith(("303", "500")), (over, status))
            self.assertIn(field, body)
            self.assertIn(code, body)
            self.assertEqual(self.worker(), before)

    def test_clean_edit_records_whole(self):
        status, _h, body = self.c.post(
            "/workers/W2290",
            dict(
                BASE,
                full_name="سارة العامل",
                job_title="Lead\tcarpenter",
                address="1 Home St\nApt 2",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[:400]))
        self.assertEqual(
            self.worker(),
            [("W2290", "سارة العامل", "Lead\tcarpenter", "1 Home St\nApt 2")],
        )


if __name__ == "__main__":
    unittest.main()
