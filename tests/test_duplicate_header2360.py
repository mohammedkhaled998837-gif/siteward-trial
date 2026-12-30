"""A duplicated import column must import nothing, named by line.

Hand calc: a roster file with two employee_id columns (A2360 then
B2360) parses to 0 rows with the duplicate named, and the screen
upload stores no worker — confirming valid rows must not store
B2360 and silently discard A2360. The same holds for hours,
training and permit files with a repeated column: 0 rows each.
A clean single-header roster imports whole: workers = 1, A2360.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.importing import (
    parse_hours,
    parse_permits,
    parse_roster,
    parse_training,
)
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITES = {"Riverside2360"}


class DuplicateHeaderParseTests(unittest.TestCase):
    def test_roster_duplicate_employee_id_imports_nothing(self):
        text = (
            "employee_id,employee_id,full_name,job_title,site,"
            "hire_date,employment_type\n"
            "A2360,B2360,Name2360,Carpenter,Riverside2360,"
            "2026-06-01,employee\n"
        )
        rows, errors, _d = parse_roster(text, site_names=SITES, slash_format="DMY")
        self.assertEqual(rows, [])
        joined = "\n".join(errors)
        self.assertIn("Line 1", joined)
        self.assertIn("duplicated column", joined)
        self.assertIn("employee_id", joined)

    def test_hours_duplicate_column_imports_nothing(self):
        text = (
            "employee_id,site,period_start,period_end,hours_worked,"
            "hours_worked\n"
            "A2360,Riverside2360,2028-01-01,2028-01-31,160,170\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names=SITES,
            employee_ids={"A2360"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        self.assertEqual(rows, [])
        self.assertIn("hours_worked", "\n".join(errors))

    def test_training_duplicate_column_imports_nothing(self):
        text = (
            "record_id,record_id,worker_id,topic,standard,"
            "training_date,trainer_or_evaluator,expiry_kind,"
            "expiry_or_review_date,trigger_event,trigger_date,evidence\n"
            "T2360A,T2360B,A2360,Fall,1926.503,2028-01-01,Trainer,"
            "card_expiry,2029-01-01,,,card\n"
        )
        rows, errors, _d = parse_training(
            text,
            worker_ids={"A2360"},
            existing_ids=set(),
            slash_format="DMY",
        )
        self.assertEqual(rows, [])
        self.assertIn("record_id", "\n".join(errors))

    def test_permits_duplicate_column_imports_nothing(self):
        text = (
            "permit_id,permit_id,type,site,location,company_id,"
            "issued_by,starts_at,ends_at,state,workers,controls,"
            "closed_at,close_note\n"
            "P2360A,P2360B,hot_work,Riverside2360,Bay,C2360,Issuer,"
            "2028-01-01T08:00,2028-01-01T16:00,open,A2360,watch,,\n"
        )
        rows, errors, _d = parse_permits(
            text,
            existing_ids=set(),
            crane_expiry={},
            site_names=SITES,
            worker_ids={"A2360"},
            company_refs={"C2360": "C2360"},
        )
        self.assertEqual(rows, [])
        self.assertIn("permit_id", "\n".join(errors))


class DuplicateHeaderScreenTests(unittest.TestCase):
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
                "name": "Riverside2360",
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
            "SELECT employee_id FROM workers ORDER BY employee_id"
        ).fetchall()
        conn.close()
        return rows

    def test_screen_duplicate_header_stores_no_worker(self):
        text = (
            "employee_id,employee_id,full_name,job_title,site,"
            "hire_date,employment_type\n"
            "A2360,B2360,Name2360,Carpenter,Riverside2360,"
            "2026-06-01,employee\n"
        )
        _s, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", text.encode())},
        )
        self.assertIn("duplicated column", body)
        self.assertIn("employee_id", body)
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.c.post(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.workers(), [])

    def test_clean_roster_imports_whole(self):
        text = (
            "employee_id,full_name,job_title,site,hire_date,"
            "employment_type\n"
            "A2360,Name2360,Carpenter,Riverside2360,2026-06-01,"
            "employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", text.encode())},
        )
        self.assertEqual(self.workers(), [("A2360",)])
