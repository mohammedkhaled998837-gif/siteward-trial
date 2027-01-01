"""Converting a drill finding into an identical open action is
refused unless separate work is ticked with a reason.

Hand calculation first (today pinned 2027-01-11): site
Alpha1050S15 opened 2026-12-01; drill DR-1050S15 on 2027-01-06,
cadence 90 days, next due 2027-04-06; expected 42, accounted 40,
missing 2. Finding "Clear stair1050S15" owner Mona1050S15 due
2027-01-20. An identical open action raised by hand first: open
actions 1. Converting with the same title/owner/due and no tick
is refused naming action #1; open actions stay 1 and the finding
stays unconverted. Converting ticked with a separate-work reason
stands: open actions 2 and the finding is linked to the new
action.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillConvertIdentical1050S15Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S15",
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
            "/drills",
            {
                "drill_id": "DR-1050S15",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Dina1050S15",
                "scenario": "Workshop fire1050S15",
                "assembly_point": "Gate B1050S15",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "90",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM emergency_drills")[0][0])
        self.post_ok(
            f"/drills/{self.pk}",
            {
                "form": "finding",
                "finding": "Clear stair1050S15",
                "owner": "Mona1050S15",
                "due_date": "2027-01-20",
            },
        )
        self.finding_id = int(self.sql("SELECT id FROM drill_findings")[0][0])
        self.post_ok(
            "/actions/new",
            {
                "title": "Clear stair1050S15",
                "description": "Raised by hand after the drill",
                "site_id": "1",
                "owner": "Mona1050S15",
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
            "finding_id": str(self.finding_id),
            "title": "Clear stair1050S15",
            "owner": "Mona1050S15",
            "due_date": "2027-01-20",
        }
        fields.update(extra)
        status, _h, body = self.c.post(f"/drills/{self.pk}", fields)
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
                "SELECT action_id FROM drill_findings WHERE id=?",
                (self.finding_id,),
            ),
            [(None,)],
        )
        status, body = self.convert(
            {
                "confirm_duplicate_action": "1",
                "duplicate_action_reason": "south stair is separate work1050S15",
            }
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM actions WHERE status='open'"), [(2,)]
        )
        linked = self.sql(
            "SELECT action_id FROM drill_findings WHERE id=?",
            (self.finding_id,),
        )
        self.assertEqual(linked, [(2,)])
