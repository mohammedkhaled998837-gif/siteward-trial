"""Reopening a closed action caps the reason like every other reason.

Closing caps its note at 10000 characters; the reopen reason was
stored whole at any length into action history and audit.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ReopenReasonLimitTests(unittest.TestCase):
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
            "/actions/new",
            {
                "title": "Fix rail",
                "site_id": "1",
                "owner": "Nadia",
                "due_date": "2028-06-20",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.aid = self.sql("SELECT MAX(id) FROM actions")[0][0]
        status, _h, body = self.c.post(
            f"/actions/{self.aid}",
            {"form": "close", "evidence_note": "Refitted", "verified_by": "Vera"},
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def counts(self):
        history = self.sql("SELECT COUNT(*) FROM action_history")[0][0]
        audit = self.sql("SELECT COUNT(*) FROM audit_log")[0][0]
        return history, audit

    def test_over_limit_reopen_reason_refused_nothing_stored(self):
        before = self.counts()
        status, _h, body = self.c.post(
            f"/actions/{self.aid}",
            {"form": "reopen", "reason": "x" * 10001},
        )
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("Reason for reopening", body)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        row = self.sql(
            "SELECT status, closed_date, verified_by, evidence_note "
            "FROM actions WHERE id=?",
            (self.aid,),
        )[0]
        self.assertEqual(row, ("closed", "2028-06-15", "Vera", "Refitted"))
        self.assertEqual(self.counts(), before)

    def test_at_limit_reopen_reason_records_whole(self):
        status, _h, body = self.c.post(
            f"/actions/{self.aid}",
            {"form": "reopen", "reason": "y" * 10000},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        row = self.sql("SELECT status FROM actions WHERE id=?", (self.aid,))[0]
        self.assertEqual(row, ("open",))
        lengths = self.sql(
            "SELECT LENGTH(detail) FROM action_history WHERE action_id=? "
            "AND event='reopened'",
            (self.aid,),
        )
        self.assertEqual(lengths, [(10000,)])
