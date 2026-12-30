"""Corrective-action text refuses trailing whitespace control chars.

Internal NUL/BEL/ESC are already refused by name; a VT/FF/NEL at the
start or end was stripped before the check, so the refusal the
README promises did not happen and the pasted value was silently
edited instead of named.

A clean Arabic action title records whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionTrailingControlCharTests(unittest.TestCase):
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

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def create(self, **over):
        fields = {
            "title": "Fix rail",
            "site_id": "1",
            "owner": "Nadia",
            "due_date": "2028-06-20",
        }
        fields.update(over)
        return self.c.post("/actions/new", fields)

    def test_create_detail_trailing_refused_clean_records(self):
        for detail, code in (
            ("bent2381\x0b", "U+000B"),
            ("bent2381\x0c", "U+000C"),
            ("\x85bent2381", "U+0085"),
        ):
            status, _h, body = self.create(description=detail)
            self.assertTrue(status.startswith("200"), (status, body))
            self.assertIn("Detail", body)
            self.assertIn(code, body)
            self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        status, _h, body = self.create(
            title="إصلاح السور",
            owner="Nadia\tHaddad",
            description="line one\nline two",
        )
        self.assertTrue(status.startswith("303"), (status, body))
        rows = self.sql("SELECT title, description, status FROM actions")
        self.assertEqual(rows, [("إصلاح السور", "line one\nline two", "open")])

    def test_close_reopen_edit_withdraw_trailing_refused(self):
        status, _h, body = self.create()
        self.assertTrue(status.startswith("303"), (status, body))
        aid = self.sql("SELECT MAX(id) FROM actions")[0][0]

        for fields, label, code in (
            (
                {
                    "form": "close",
                    "evidence_note": "Refitted\x0b",
                    "verified_by": "Vera",
                },
                "Closing note",
                "U+000B",
            ),
            (
                {
                    "form": "close",
                    "evidence_note": "Refitted",
                    "verified_by": "Vera\x0c",
                },
                "Verified by",
                "U+000C",
            ),
            (
                {
                    "form": "close",
                    "evidence_note": "\x85Refitted",
                    "verified_by": "Vera",
                },
                "Closing note",
                "U+0085",
            ),
        ):
            status, _h, body = self.c.post(f"/actions/{aid}", fields)
            self.assertTrue(status.startswith("200"), (status, body))
            self.assertIn(label, body)
            self.assertIn(code, body)
            self.assertEqual(
                self.sql("SELECT status FROM actions WHERE id=?", (aid,)),
                [("open",)],
            )
        status, _h, body = self.c.post(
            f"/actions/{aid}",
            {
                "form": "close",
                "evidence_note": "Refitted\nchecked",
                "verified_by": "Vera\tHaddad",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

        status, _h, body = self.c.post(
            f"/actions/{aid}", {"form": "reopen", "reason": "still bent\x0b"}
        )
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("Reason for reopening", body)
        self.assertIn("U+000B", body)
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)),
            [("closed",)],
        )
        status, _h, body = self.c.post(
            f"/actions/{aid}", {"form": "reopen", "reason": "still bent"}
        )
        self.assertTrue(status.startswith("303"), (status, body))

        status, _h, body = self.c.post(
            f"/actions/{aid}/edit",
            {
                "title": "Fix rail",
                "site_id": "1",
                "owner": "Nadia",
                "due_date": "2028-06-20",
                "description": "bent2381\x0c",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("Detail", body)
        self.assertIn("U+000C", body)
        self.assertEqual(
            self.sql("SELECT description FROM actions WHERE id=?", (aid,)),
            [("",)],
        )

        status, _h, body = self.c.post(
            f"/actions/{aid}/withdraw", {"reason": "duplicate entry\x85"}
        )
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("Withdraw reason", body)
        self.assertIn("U+0085", body)
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)),
            [("open",)],
        )
        status, _h, body = self.c.post(
            f"/actions/{aid}/withdraw", {"reason": "duplicate entry"}
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)),
            [("withdrawn",)],
        )
