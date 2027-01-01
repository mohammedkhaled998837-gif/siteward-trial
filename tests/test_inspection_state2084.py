"""Withdraw/restore/reopen re-check the recorded state at the final step.

A second withdraw (fresh form from another window) must not bury the
first withdraw reason under a second audit row, restoring a record
that was never withdrawn must not write a false "restored" row,
reopening an open observation must not write a false "reopened" row,
and a blank withdraw reason is refused. Hand calc: 1 inspection,
1 observation; legitimate audit events are withdrawn+restored for the
inspection and withdrawn+restored+closed+reopened for the
observation; every refused repeat adds 0 audit rows, changes 0 fields.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionStateGuardTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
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
                "name": "Quay2084",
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
        self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara2084",
                "area": "Steel",
                "status": "done",
            },
        )
        self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Missing guardrail2084",
                "location": "Level 2",
                "severity": "high",
                "observer": "Sara2084",
                "observed_date": "2026-02-01",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def audit(self, entity, entity_id):
        return self.sql(
            "SELECT event, detail FROM audit_log "
            "WHERE entity=? AND entity_id=? ORDER BY id",
            (entity, str(entity_id)),
        )

    def test_inspection_withdraw_restore_guards(self):
        # Blank reason refused, nothing recorded.
        _s, _h, body = self.c.post("/inspections/1/withdraw", {"reason": "  "})
        self.assertIn("reason", body.lower())
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(0,)])
        self.assertEqual(self.audit("inspection", 1), [])

        # Restore before any withdraw refused, no false audit row.
        _s, _h, body = self.c.post("/inspections/1/restore")
        self.assertIn("not withdrawn", body.lower())
        self.assertEqual(self.audit("inspection", 1), [])

        # Legitimate withdraw, then a second withdraw refused naming
        # the first reason; audit history unchanged.
        self.c.post("/inspections/1/withdraw", {"reason": "wrong site2084"})
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(1,)])
        _s, _h, body = self.c.post("/inspections/1/withdraw", {"reason": "second2084"})
        self.assertIn("already withdrawn", body.lower())
        self.assertIn("wrong site2084", body)
        self.assertEqual(self.audit("inspection", 1), [("withdrawn", "wrong site2084")])

        # Restore works once; the second restore is refused.
        self.c.post("/inspections/1/restore", {"reason": "round confirmed2084"})
        self.assertEqual(self.sql("SELECT withdrawn FROM inspections"), [(0,)])
        _s, _h, body = self.c.post("/inspections/1/restore")
        self.assertIn("not withdrawn", body.lower())
        self.assertEqual(
            self.audit("inspection", 1),
            [
                ("withdrawn", "wrong site2084"),
                ("restored", "withdraw was: wrong site2084 — round confirmed2084"),
            ],
        )

    def test_observation_withdraw_restore_reopen_guards(self):
        # Reopening an open observation refused, no false audit row.
        _s, _h, body = self.c.post("/observations/1/reopen")
        self.assertIn("not closed", body.lower())
        self.assertEqual(self.audit("observation", 1), [])

        # Blank reason and early restore refused.
        _s, _h, body = self.c.post("/observations/1/withdraw", {"reason": ""})
        self.assertIn("reason", body.lower())
        _s, _h, body = self.c.post("/observations/1/restore")
        self.assertIn("not withdrawn", body.lower())
        self.assertEqual(self.sql("SELECT withdrawn FROM observations"), [(0,)])
        self.assertEqual(self.audit("observation", 1), [])

        # Legitimate withdraw; second refused naming the first reason.
        self.c.post("/observations/1/withdraw", {"reason": "duplicate2084"})
        _s, _h, body = self.c.post("/observations/1/withdraw", {"reason": "again2084"})
        self.assertIn("already withdrawn", body.lower())
        self.assertIn("duplicate2084", body)
        self.assertEqual(self.audit("observation", 1), [("withdrawn", "duplicate2084")])

        # Restore once; second restore refused.
        self.c.post("/observations/1/restore", {"reason": "sheet confirmed2084"})
        self.assertEqual(self.sql("SELECT withdrawn FROM observations"), [(0,)])
        _s, _h, body = self.c.post("/observations/1/restore")
        self.assertIn("not withdrawn", body.lower())

        # Close then reopen still works exactly once.
        self.c.post("/observations/1/close", {"closure_note": "fixed2084"})
        self.c.post("/observations/1/reopen", {"reason": "guard removed2084"})
        self.assertEqual(
            self.sql("SELECT status, closure_note FROM observations"),
            [("open", "")],
        )
        _s, _h, body = self.c.post("/observations/1/reopen")
        self.assertIn("not closed", body.lower())
        self.assertEqual(
            self.audit("observation", 1),
            [
                ("withdrawn", "duplicate2084"),
                ("restored", "withdraw was: duplicate2084 — sheet confirmed2084"),
                ("closed", "fixed2084"),
                ("reopened", "closure was: fixed2084 — guard removed2084"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
