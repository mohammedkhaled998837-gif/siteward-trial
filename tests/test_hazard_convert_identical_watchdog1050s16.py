"""Converting a hazard report into an identical open action is
refused unless separate work is ticked with a reason.

Hand calculation first (today pinned 2027-01-11): site
Alpha1050S16 opened 2026-12-01; hazard HZ-1050S16 reported
2027-01-06. An identical open action raised by hand first
(title "Refit guard1050S16", owner Mona1050S16, due
2027-01-20): open actions 1. Converting with the same
title/owner/due and no tick is refused naming action #1; open
actions stay 1 and the report stays unconverted. Ticked with
no reason is refused too. Ticked with a separate-work reason
stands: open actions 2, report linked to action #2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HazardConvertIdentical1050S16Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S16",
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
            "/hazards",
            {
                "report_id": "HZ-1050S16",
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-06",
                "reporter": "Dana1050S16",
                "location": "Bay 3",
                "description": "Guard rail missing HZ-1050S16",
                "immediate_action": "Area cordoned",
            },
        )
        self.post_ok(
            "/actions/new",
            {
                "title": "Refit guard1050S16",
                "description": "Raised by hand from the report",
                "site_id": "1",
                "owner": "Mona1050S16",
                "due_date": "2027-01-20",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def convert(self, extra: dict[str, str]) -> tuple[str, str]:
        fields = {
            "title": "Refit guard1050S16",
            "owner": "Mona1050S16",
            "due_date": "2027-01-20",
        }
        fields.update(extra)
        status, _h, body = self.c.post("/hazards/1/convert", fields)
        return str(status), str(body)

    def test_convert_identical_open_action_refused_until_ticked(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        status, _h, body = self.c.request("GET", "/hazards/1")
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertIn("confirm_duplicate_action", body)
        self.assertIn("duplicate_action_reason", body)
        status, body = self.convert({})
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertIn("identical open action", body)
        self.assertIn("#1", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1"), [(None,)]
        )
        status, body = self.convert({"confirm_duplicate_action": "1"})
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1"), [(None,)]
        )
        status, body = self.convert(
            {
                "confirm_duplicate_action": "1",
                "duplicate_action_reason": "north gate guard is separate work1050S16",
            }
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(2,)]
        )
        self.assertEqual(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1"), [(2,)]
        )
