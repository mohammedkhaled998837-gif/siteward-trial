"""Ladder inspection overdue / failed named on Today.

Hand expectation, written before running. Today 2027-01-11.
- LD-2368, entered period 7 days, passed 2027-01-02, so next
  due 2027-01-09: 2 days overdue on 2027-01-11.
- LD2-2368, period 30 days, failed 2027-01-10 "rung cracked":
  do not use until repaired and passing.
- LD3-2368, period 30 days, passed 2027-01-11: cleared, due
  2027-02-10, never on the morning card.
Today must name LD-2368 and LD2-2368 with site, due/fail date
and defect; reopening keeps them. Passing both on 2027-01-11
from the ladder screen clears only them. (Measured: the shared
equipment cards already name ladders this way, so this is a
no-defect slice, not a second ladder card.)
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderMorningWd2368Tests(unittest.TestCase):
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

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def ladder(self, item_id: str, interval: str) -> int:
        self.post_ok(
            "/ladders",
            {
                "item_id": item_id,
                "description": "extension ladder2368",
                "site": "Alpha Yard2368",
                "basis": "days",
                "interval_days": interval,
            },
        )
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def inspect(self, pk: int, when: str, result: str, notes: str = "") -> None:
        self.post_ok(
            f"/ladders/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Comp2368",
                "result": result,
                "notes": notes,
            },
        )

    def test_overdue_and_failed_ladders_named_until_passing(self) -> None:
        ld = self.ladder("LD-2368", "7")
        ld2 = self.ladder("LD2-2368", "30")
        ld3 = self.ladder("LD3-2368", "30")
        self.inspect(ld, "2027-01-02", "pass")
        self.inspect(ld2, "2027-01-10", "fail", "rung cracked2368")
        self.inspect(ld3, "2027-01-11", "pass")

        home = self.today()
        self.assertIn("Equipment inspections due", home)
        self.assertIn("Out of service equipment", home)
        self.assertIn("LD-2368", home)
        self.assertIn("Alpha Yard2368", home)
        self.assertIn("2027-01-09", home)
        self.assertIn("2 days overdue", home)
        self.assertIn("LD2-2368", home)
        self.assertIn("out of service 1 day", home)
        self.assertIn("rung cracked2368", home)
        self.assertNotIn("LD3-2368", home)

        # Reopening the app keeps both named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        home = self.today()
        self.assertIn("LD-2368", home)
        self.assertIn("LD2-2368", home)

        # Passing inspections today clear only those ladders.
        self.inspect(ld, "2027-01-11", "pass")
        self.inspect(ld2, "2027-01-11", "pass", "rung replaced2368")
        home = self.today()
        self.assertNotIn("LD-2368", home)
        self.assertNotIn("LD2-2368", home)
