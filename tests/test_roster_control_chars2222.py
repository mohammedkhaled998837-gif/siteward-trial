"""Roster import must refuse control characters by line.

Hand calc: a full_name with a NUL, an employee_id with a BEL, a
job_title with an ESC and an address with a DEL are each refused
naming Line 2, the field and the character code, and store no
worker (workers stay 0). A clean row with an Arabic name and a tab
inside the job title imports: workers = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = "employee_id,full_name,job_title,site,hire_date,employment_type,address\n"


class RosterControlCharsTests(unittest.TestCase):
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
                "name": "Riverside2222",
                "street_address": "1 River Rd",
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

    def tearDown(self):
        os.unlink(self.db)

    def workers(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT employee_id, full_name FROM workers ORDER BY employee_id"
        ).fetchall()
        conn.close()
        return rows

    def import_roster(self, row):
        return self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", (HEADER + row).encode())},
        )

    def test_control_characters_refused_by_line_nothing_stored(self):
        cases = [
            ("E2222A", "A\x00B", "Carpenter", "1 River Rd", "full_name", "U+0000"),
            ("E\x07A", "Nadia2222", "Carpenter", "1 River Rd", "employee_id", "U+0007"),
            ("E2222B", "Nadia2222", "J\x1b[31m", "1 River Rd", "job_title", "U+001B"),
            ("E2222C", "Nadia2222", "Carpenter", "1\x7f Rd", "address", "U+007F"),
        ]
        for emp, name, job, address, field, code in cases:
            _s, _h, body = self.import_roster(
                f"{emp},{name},{job},Riverside2222,2028-01-01,employee,{address}\n"
            )
            self.assertIn("Line 2", body)
            self.assertIn(field, body)
            self.assertIn(code, body)
        self.assertEqual(self.workers(), [])

    def test_clean_arabic_and_tab_import(self):
        _s, _h, body = self.import_roster(
            "E2222D,ناديا,Lead\tCarpenter,Riverside2222,"
            "2028-01-01,employee,1 River Rd\n"
        )
        self.assertIn("1", body)
        rows = self.workers()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], "E2222D")
        self.assertIn("ناديا", rows[0][1])
