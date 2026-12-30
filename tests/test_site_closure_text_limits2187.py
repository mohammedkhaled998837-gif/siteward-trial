"""Site-closure disposition text limits.

Closing an action from its own screen caps evidence at 10000 and
verified-by at 300, action owners cap at 300, and closure/reopen
reasons cap at 10000, but the closure form's per-action transfer
owner, evidence and verified-by fields capped nothing, so a pasted
column shift stored a 100,500-character owner whole into the action,
its history and audit on a closed site. Transfer owner and
verified-by are capped at 300, evidence at 10000, refused by name
saving nothing; values exactly at the limit record whole.
Hand calc: 301 > 300 refused, 300 records; 10001 > 10000 refused,
10000 records; site closes only on the boundary attempt.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteClosureTextLimitsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Closure Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Closure Yard",
                "is_establishment": "1",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "opened_date": "2027-04-01",
            },
        )
        for title in ("Fix gate", "Fix rail"):
            status, _h, _b = self.c.post(
                "/actions/new",
                {
                    "title": title,
                    "owner": "Sara",
                    "due_date": "2027-04-20",
                    "site_id": "1",
                    "description": "detail",
                },
            )
            assert status.startswith("303"), status

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def close(self, **fields):
        base = {"closed_date": "2027-04-15", "closure_reason": "Project done"}
        base.update(fields)
        return self.c.post("/sites/1/close", base)

    def test_over_limit_dispositions_refused_nothing_saved(self):
        status, _h, body = self.close(
            action_owner_1="o" * 301,
            action_evidence_2="e" * 10001,
            action_verified_2="v" * 301,
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("301", body)
        self.assertIn("10001", body)
        self.assertIn("300", body)
        self.assertIn("10000", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])
        self.assertEqual(
            self.sql("SELECT owner,status,evidence_note,verified_by FROM actions"),
            [("Sara", "open", "", ""), ("Sara", "open", "", "")],
        )

    def test_boundary_lengths_close_site(self):
        status, _h, _b = self.close(
            action_owner_1="o" * 300,
            action_evidence_2="e" * 10000,
            action_verified_2="v" * 300,
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-04-15",)])
        self.assertEqual(
            self.sql(
                "SELECT length(owner),status,length(evidence_note),"
                "length(verified_by) FROM actions ORDER BY id"
            ),
            [(300, "open", 0, 0), (4, "closed", 10000, 300)],
        )
