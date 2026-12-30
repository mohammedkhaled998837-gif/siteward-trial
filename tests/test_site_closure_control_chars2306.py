"""Site closure/reopen control characters refused by name.

The closure form caps lengths (names 300, evidence and reasons
10000) but guarded character class nowhere, so a pasted binary
column shift froze NUL/escape bytes into the closed site's reason,
the transferred action's owner and evidence, and audit history.
Control characters (Unicode category Cc) in the closure reason,
transfer owner, closure evidence, verified-by, entry owner and
reopen reason are refused by name, naming field and code, saving
nothing; tab is allowed, newline/CR stay allowed in long text,
and ordinary English text records whole.
Hand calc: NUL/BEL/ESC/DEL in one close refused naming
U+0000/U+0007/U+001B/U+007F, site open, actions unchanged; clean
name + tab + two-line evidence closes; VT reopen reason refused
U+000B still closed; clean two-line reopen reason reopens.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteClosureControlCharsTests(unittest.TestCase):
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

    def test_poisoned_close_refused_clean_close_and_reopen_record(self):
        status, _h, body = self.c.post(
            "/sites/1/close",
            {
                "closed_date": "2027-04-15",
                "closure_reason": "Done\x00",
                "action_owner_1": "Sara\x07",
                "action_evidence_2": "photo\x1b",
                "action_verified_2": "Omar\x7f",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        for code in ("U+0000", "U+0007", "U+001B", "U+007F"):
            self.assertIn(code, body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])
        self.assertEqual(
            self.sql("SELECT owner,status,evidence_note,verified_by FROM actions"),
            [("Sara", "open", "", ""), ("Sara", "open", "", "")],
        )
        status, _h, _b = self.c.post(
            "/sites/1/close",
            {
                "closed_date": "2027-04-15",
                "closure_reason": "Project finished",
                "action_owner_1": "Layla\tHassan",
                "action_evidence_2": "Gate photo\nverified",
                "action_verified_2": "Omar",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-04-15",)])
        self.assertEqual(
            self.sql(
                "SELECT owner,status,evidence_note,verified_by FROM actions ORDER BY id"
            ),
            [
                ("Layla\tHassan", "open", "", ""),
                ("Sara", "closed", "Gate photo\nverified", "Omar"),
            ],
        )
        status, _h, body = self.c.post("/sites/1/reopen", {"reason": "Returned\x0b"})
        self.assertIn("U+000B", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-04-15",)])
        status, _h, _b = self.c.post(
            "/sites/1/reopen", {"reason": "New phase\nstarted"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])
