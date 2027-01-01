"""Plan occurrence cancel/restore events stay named on the plan.

Hand calculation first (today 2027-02-01, a Monday):
- One weekly plan item active 2027-02-01..2027-02-28, Mondays:
  occurrences due 2027-02-01, 08, 15, 22 = planned 4.
- Cancel the 2027-02-01 occurrence (area closed10900):
  cancelled 1, denominator 4-1=3.
- Restore it (area reopened10900): cancelled 0, denominator 4,
  and the plan screen still names both events with reasons.
- Cancel again (wrong item10900): cancelled 1, denominator 3,
  all three events named in order.
- Complete the 2027-02-08 occurrence early on 2027-02-01 by
  Layla10900, restore it (completed on wrong occurrence10900):
  open again, completion and restore reason both named.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanOccurrenceHistoryWd10900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 1)))
        self.post_ok(
            "/sites",
            {
                "name": "Plan Site10900",
                "street_address": "1 Plan Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        site_id = self.sql("SELECT id FROM sites")[0][0]
        self.post_ok(
            "/plan/items",
            {
                "site_id": str(site_id),
                "area": "Whole site",
                "title": "General site inspection10900",
                "item_type": "general",
                "basis": "owner",
                "frequency_kind": "weekly",
                "weekday": "0",
                "interval_days": "",
                "anchor_date": "",
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": "Layla10900",
                "competence_recorded": "yes",
                "active_from": "2027-02-01",
                "active_to": "2027-02-28",
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )
        self.post_ok("/plan/generate", {"month": "2027-02"})
        self.occ = [
            row[0]
            for row in self.sql("SELECT id FROM plan_occurrences ORDER BY due_date, id")
        ]
        self.assertEqual(len(self.occ), 4)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def plan(self) -> str:
        status, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=2027-02-01")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        return str(body)

    def test_cancel_restore_history_named(self) -> None:
        first, second = self.occ[0], self.occ[1]
        self.post_ok(
            f"/plan/occurrences/{first}/cancel", {"reason": "area closed10900"}
        )
        body = self.plan()
        self.assertIn("denominator 3", body)
        self.assertIn("area closed10900", body)

        self.post_ok(
            f"/plan/occurrences/{first}/restore", {"reason": "area reopened10900"}
        )
        body = self.plan()
        self.assertIn("denominator 4", body)
        # Both events stay named after the restore, in order.
        self.assertIn("cancel: area closed10900", body)
        self.assertIn("restore: area reopened10900", body)
        self.assertLess(
            body.index("cancel: area closed10900"),
            body.index("restore: area reopened10900"),
        )

        self.post_ok(f"/plan/occurrences/{first}/cancel", {"reason": "wrong item10900"})
        body = self.plan()
        self.assertIn("denominator 3", body)
        for text in (
            "cancel: area closed10900",
            "restore: area reopened10900",
            "cancel: wrong item10900",
        ):
            self.assertIn(text, body)
        self.assertLess(
            body.index("restore: area reopened10900"),
            body.index("cancel: wrong item10900"),
        )

        self.post_ok(
            f"/plan/occurrences/{second}/complete",
            {
                "completed_date": "2027-02-01",
                "completed_by": "Layla10900",
                "equipment_decision": "",
            },
        )
        self.post_ok(
            f"/plan/occurrences/{second}/restore",
            {"reason": "completed on wrong occurrence10900"},
        )
        body = self.plan()
        self.assertIn("complete: 2027-02-01", body)
        self.assertIn("restore: completed on wrong occurrence10900", body)
        self.assertEqual(
            self.sql("SELECT status FROM plan_occurrences WHERE id=?", (second,)),
            [("open",)],
        )
