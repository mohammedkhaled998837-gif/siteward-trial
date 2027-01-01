"""Plan generation creates no occurrence outside a site's life.

Hand calculation first (today 2027-01-11, a Monday):
Alpha0927M1 opened 2026-12-01 with a weekly Monday item active
2027-01-04..2027-02-28 (Mondays Jan 4/11/18/25, Feb 1/8/15/22).
Closing Alpha0927M1 on 2027-01-08 stands. Generating 2027-01
then owes only Jan 4, the one Monday inside its life: 1
generated, 1 occurrence, the 3 later Mondays named outside its
life. Generating 2027-02 makes 0. Beta0927M1 opened 2027-01-05
with the same item active 2027-01-04..2027-01-31: generating
2027-01 makes Jan 11/18/25 only (Jan 4 is before Beta opened),
3 new, 4 occurrences in all.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanGenerateSiteLifeWatchdog0927M1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def site(self, name: str, opened: str) -> None:
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": name,
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": opened,
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def item(self, site_id: int, active_to: str) -> None:
        status, _h, body = self.c.post(
            "/plan/items",
            {
                "site_id": str(site_id),
                "area": "Whole site0927M1",
                "title": "General inspection0927M1",
                "item_type": "general",
                "basis": "owner0927M1",
                "frequency_kind": "weekly",
                "weekday": "0",
                "interval_days": "",
                "anchor_date": "",
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": "Mona0927M1",
                "competence_recorded": "yes",
                "active_from": "2027-01-04",
                "active_to": active_to,
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def occurrences(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT i.site_id, o.due_date FROM plan_occurrences o "
            "JOIN plan_items i ON i.id=o.item_id ORDER BY i.site_id, o.due_date"
        )

    def test_generate_clips_to_site_life(self) -> None:
        self.site("Alpha0927M1", "2026-12-01")
        self.item(1, "2027-02-28")
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "done0927m1"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-01"})
        self.assertIn("1 generated", body)
        self.assertIn("Alpha0927M1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.occurrences(), [(1, "2027-01-04")])
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("0 generated", body)
        self.assertEqual(self.occurrences(), [(1, "2027-01-04")])

        self.site("Beta0927M1", "2027-01-05")
        self.item(2, "2027-01-31")
        _s, _h, body = self.c.post("/plan/generate", {"month": "2027-01"})
        self.assertIn("3 generated", body)
        self.assertIn("Beta0927M1", body)
        self.assertIn("2027-01-05", body)
        self.assertEqual(
            self.occurrences(),
            [
                (1, "2027-01-04"),
                (2, "2027-01-11"),
                (2, "2027-01-18"),
                (2, "2027-01-25"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
