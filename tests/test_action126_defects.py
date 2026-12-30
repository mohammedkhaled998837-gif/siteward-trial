"""Task 126: corrective-action defects found by reviewer task 112.

Each test fails on the pre-fix code: withdraw without a reason,
reopening an already-open action, editing in an invalid due date,
creating against a nonexistent site (HTTP 500), and restoring a
withdrawn closed action as open/overdue.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ActionDefectTests(unittest.TestCase):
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
                "name": "Riverside Tower",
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

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def make_action(self, title="Fix guardrail126", due="2028-06-10"):
        status, _h, body = self.c.post(
            "/actions/new",
            {"title": title, "site_id": "1", "owner": "Nadia126", "due_date": due},
        )
        self.assertTrue(status.startswith("303"), (status, body))
        return self.sql("SELECT MAX(id) FROM actions")[0][0]

    def test_withdraw_requires_reason(self):
        aid = self.make_action()
        _s, _h, body = self.c.post(f"/actions/{aid}/withdraw", {"reason": "  "})
        self.assertIn("reason is required", body.lower())
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)), [("open",)]
        )
        # With a reason it still works.
        status, _h, _b = self.c.post(
            f"/actions/{aid}/withdraw", {"reason": "Duplicate126"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)), [("withdrawn",)]
        )

    def test_reopen_only_closed(self):
        aid = self.make_action()
        _s, _h, body = self.c.post(
            f"/actions/{aid}", {"form": "reopen", "reason": "Fake reopen126"}
        )
        self.assertIn("only a closed", body.lower())
        self.assertIn("open", body.lower())
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)), [("open",)]
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM action_history WHERE action_id=? "
                "AND event='reopened'",
                (aid,),
            ),
            [(0,)],
        )

    def test_edit_bad_due_date_refused_named(self):
        aid = self.make_action()
        _s, _h, body = self.c.post(
            f"/actions/{aid}/edit",
            {
                "title": "Fix guardrail126",
                "description": "",
                "site_id": "1",
                "owner": "Nadia126",
                "due_date": "2028-13-40",
            },
        )
        self.assertIn("2028-13-40", body)
        self.assertIn("not a valid date", body.lower())
        self.assertEqual(
            self.sql("SELECT due_date FROM actions WHERE id=?", (aid,)),
            [("2028-06-10",)],
        )
        _s, _h, overdue = self.c.request("GET", "/actions?view=overdue")
        self.assertIn("Fix guardrail126", overdue)

    def test_ghost_site_named_refusal_not_500(self):
        status, _h, body = self.c.post(
            "/actions/new",
            {
                "title": "Ghost126",
                "site_id": "999",
                "owner": "Omar126",
                "due_date": "2028-06-20",
            },
        )
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("999", body)
        self.assertIn("does not exist", body.lower())
        self.assertEqual(self.sql("SELECT COUNT(*) FROM actions"), [(0,)])
        # Same ghost through the edit form.
        aid = self.make_action()
        status, _h, body = self.c.post(
            f"/actions/{aid}/edit",
            {
                "title": "Fix guardrail126",
                "description": "",
                "site_id": "999",
                "owner": "Nadia126",
                "due_date": "2028-06-10",
            },
        )
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("999", body)
        self.assertIn("does not exist", body.lower())
        self.assertEqual(
            self.sql("SELECT site_id FROM actions WHERE id=?", (aid,)), [(1,)]
        )

    def test_restore_returns_prior_state_closed(self):
        aid = self.make_action()
        self.c.post(
            f"/actions/{aid}",
            {"form": "close", "evidence_note": "Refitted126", "verified_by": "Vera126"},
        )
        self.assertEqual(
            self.sql(
                "SELECT status, closed_date, verified_by FROM actions WHERE id=?",
                (aid,),
            ),
            [("closed", "2028-06-15", "Vera126")],
        )
        self.c.post(f"/actions/{aid}/withdraw", {"reason": "Entered twice126"})
        status, _h, _b = self.c.post(f"/actions/{aid}/restore")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT status, closed_date, verified_by, "
                "evidence_note FROM actions WHERE id=?",
                (aid,),
            ),
            [("closed", "2028-06-15", "Vera126", "Refitted126")],
        )
        _s, _h, overdue = self.c.request("GET", "/actions?view=overdue")
        self.assertNotIn("Fix guardrail126", overdue)
        _s, _h, detail = self.c.request("GET", f"/actions/{aid}")
        self.assertIn("Status: closed", detail)

    def test_restore_open_returns_open(self):
        aid = self.make_action()
        self.c.post(f"/actions/{aid}/withdraw", {"reason": "Duplicate126"})
        self.c.post(f"/actions/{aid}/restore")
        self.assertEqual(
            self.sql("SELECT status FROM actions WHERE id=?", (aid,)), [("open",)]
        )


if __name__ == "__main__":
    unittest.main()
