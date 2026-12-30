"""Roster import must obey the worker edit screen's text caps.

Hand calc: the edit screen caps Employee ID, Full name and Job
title at 300 characters and Address at 1000. A roster row with a
301-character full_name is refused by line naming the field, its
length and the limit, and stores no worker; the same for a
301-character employee_id and job_title and a 1001-character
address. A row exactly at the limits (full_name 300, address
1000) imports whole: stored workers = 1, lengths 300 and 1000.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = "employee_id,full_name,job_title,site,hire_date,employment_type,address\n"


class RosterTextCapsTests(unittest.TestCase):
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
                "name": "Riverside2153",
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
            "SELECT employee_id, length(full_name), length(address) "
            "FROM workers ORDER BY employee_id"
        ).fetchall()
        conn.close()
        return rows

    def import_roster(self, row):
        return self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", (HEADER + row).encode())},
        )

    def test_over_limit_fields_refused_by_line_nothing_stored(self):
        cases = [
            ("E" * 301, "Nadia2153", "Carpenter", "1 River Rd", "employee_id", "301"),
            ("E2153A", "N" * 301, "Carpenter", "1 River Rd", "full_name", "301"),
            ("E2153B", "Nadia2153", "J" * 301, "1 River Rd", "job_title", "301"),
            ("E2153C", "Nadia2153", "Carpenter", "A" * 1001, "address", "1001"),
        ]
        for emp, name, job, address, field, length in cases:
            _s, _h, body = self.import_roster(
                f"{emp},{name},{job},Riverside2153,2028-01-01,employee,{address}\n"
            )
            self.assertIn(field, body)
            self.assertIn(length, body)
            self.assertIn("Line 2", body)
        self.assertEqual(self.workers(), [])

    def test_exactly_at_limit_imports_whole(self):
        _s, _h, body = self.import_roster(
            f"E2153D,{'N' * 300},Carpenter,Riverside2153,"
            f"2028-01-01,employee,{'A' * 1000}\n"
        )
        self.assertIn("1", body)
        self.assertEqual(self.workers(), [("E2153D", 300, 1000)])
