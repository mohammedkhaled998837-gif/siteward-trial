"""Converting a committee decision into an identical open action
is refused unless separate work is ticked with a reason.

Hand calculation first (today pinned 2027-01-11): site
Alpha1050S10 opened 2026-12-01; meeting SC-1050S10 on 2027-01-06,
cadence 30 days, next due 2027-02-05. Decision "Refit
guard1050S10" owner Mona1050S10 due 2027-01-20. An identical open
action raised by hand first: open actions 1. Converting with the
same title/owner/due and no tick is refused naming action #1;
open actions stay 1 and the decision stays unconverted.
Converting ticked with a separate-work reason stands: open
actions 2 and the decision is linked to the new action.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CommitteeConvertIdentical1050S10Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S10",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/committee",
            {
                "meeting_id": "SC-1050S10",
                "site_id": "1",
                "meeting_date": "2027-01-06",
                "chair": "Dina1050S10",
                "cadence_days": "30",
                "notes": "January committee",
            },
        )
        self.pk = int(self.sql("SELECT id FROM committee_meetings")[0][0])
        self.post_ok(
            f"/committee/{self.pk}",
            {
                "form": "decision",
                "decision": "Refit guard1050S10",
                "owner": "Mona1050S10",
                "due_date": "2027-01-20",
            },
        )
        self.decision_id = int(self.sql("SELECT id FROM committee_decisions")[0][0])
        self.post_ok(
            "/actions/new",
            {
                "title": "Refit guard1050S10",
                "description": "Raised by hand from the minutes",
                "site_id": "1",
                "owner": "Mona1050S10",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def convert(self, extra: dict[str, str]) -> tuple[str, str]:
        fields = {
            "form": "convert",
            "decision_id": str(self.decision_id),
            "title": "Refit guard1050S10",
            "owner": "Mona1050S10",
            "due_date": "2027-01-20",
        }
        fields.update(extra)
        status, _h, body = self.c.post(f"/committee/{self.pk}", fields)
        return str(status), str(body)

    def test_convert_identical_open_action_refused_until_ticked(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        status, body = self.convert({})
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertIn("identical open action", body)
        self.assertIn("#1", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        self.assertEqual(
            self.sql(
                "SELECT action_id FROM committee_decisions WHERE id=?",
                (self.decision_id,),
            ),
            [(None,)],
        )
        status, body = self.convert(
            {
                "confirm_duplicate_action": "1",
                "duplicate_action_reason": ("north gate guard is separate work1050S10"),
            }
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(2,)]
        )
        linked = self.sql(
            "SELECT action_id FROM committee_decisions WHERE id=?",
            (self.decision_id,),
        )
        self.assertEqual(linked, [(2,)])
