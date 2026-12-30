"""Closure evidence of a closed, verified corrective action cannot
be deleted out from under the closure: the delete is refused by
name and the bytes stay. Reopening the action with a reason is the
recorded way to correct a wrong attachment, after which the delete
works again. A withdrawn action that was closed keeps its closure
evidence the same way, because restoring it returns it to closed."""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"


class EvidenceDelete538Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co538",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Quay538",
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
            "/actions/new",
            {
                "title": "Install guardrail538",
                "site_id": "1",
                "owner": "Omar538",
                "due_date": "2026-02-10",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def close_with_evidence(self):
        status, _h, _b = self.c.post(
            "/actions/1",
            {"form": "close", "evidence_note": "photo538", "verified_by": "Mona538"},
            files={"evidence": ("evidence538.jpg", JPEG)},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT status, verified_by FROM actions"), [("closed", "Mona538")]
        )
        self.assertEqual(
            self.sql("SELECT id, filename, length(data) FROM photos"),
            [(1, "evidence538.jpg", len(JPEG))],
        )

    def test_closed_action_evidence_delete_refused_named(self):
        self.close_with_evidence()
        status, _h, body = self.c.post("/photos/1/delete")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("evidence538.jpg", body)
        self.assertIn("closed", body)
        self.assertIn("Mona538", body)
        self.assertIn("reopen", body.lower())
        self.assertIn("Nothing was deleted", body)
        # Bytes and closure record untouched, no delete audited.
        self.assertEqual(
            self.sql("SELECT filename, length(data) FROM photos"),
            [("evidence538.jpg", len(JPEG))],
        )
        self.assertEqual(
            self.sql("SELECT status, verified_by, evidence_note FROM actions"),
            [("closed", "Mona538", "photo538")],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE "
                "entity='photo' AND event='deleted'"
            ),
            [(0,)],
        )
        # The evidence is still downloadable.
        status, _h, _b = self.c.request("GET", "/photos/1")
        self.assertTrue(status.startswith("200"), status)

    def test_withdrawn_closed_action_evidence_delete_refused(self):
        self.close_with_evidence()
        self.c.post("/actions/1/withdraw", {"reason": "entered twice538"})
        self.assertEqual(self.sql("SELECT status FROM actions"), [("withdrawn",)])
        status, _h, body = self.c.post("/photos/1/delete")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("Nothing was deleted", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(1,)])
        # Restoring returns it to closed, evidence still there.
        self.c.post("/actions/1/restore")
        self.assertEqual(self.sql("SELECT status FROM actions"), [("closed",)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(1,)])

    def test_reopen_with_reason_then_delete_works(self):
        self.close_with_evidence()
        status, _h, _b = self.c.post(
            "/actions/1", {"form": "reopen", "reason": "wrong photo attached538"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT status FROM actions"), [("open",)])
        status, _h, _b = self.c.post("/photos/1/delete")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(0,)])
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE "
                "entity='photo' AND event='deleted'"
            ),
            [(1,)],
        )

    def test_observation_photo_delete_still_works(self):
        self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara538",
                "area": "Steel538",
                "status": "done",
            },
        )
        self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Missing rail538",
                "location": "Level 2",
                "severity": "high",
                "observer": "Sara538",
                "observed_date": "2026-02-01",
            },
            files={"photo": ("edge538.jpg", JPEG)},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(1,)])
        status, _h, _b = self.c.post("/photos/1/delete")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM photos"), [(0,)])


if __name__ == "__main__":
    unittest.main()
