"""Ladder registered or inspected outside site life refused by name.

Hand calculation first (today 2027-01-11, registration day):
Alpha121000 opened 2026-12-01. LD-121000 registered there stands
(live 1), its 2027-01-08 inspection stands (inspections 1), then
Alpha121000 closes 2027-01-08. An inspection dated 2027-01-09 is
after closure: refused naming Alpha121000 and 2027-01-08,
inspections stay 1; registering LD-121001 at Alpha121000 today is
refused naming the closure, live stays 1. Beta121000 opened
2027-01-05: LD-121002 registered stands (live 2), an inspection
dated 2027-01-04 is before opening and refused naming Beta121000
and 2027-01-05, and a 2027-01-09 inspection stands (inspections
2). Closing Beta121000 at 2027-01-08 would strand that inspection,
so closure is refused naming the ladder inspection and Beta121000
stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderSiteLifeWd121000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha121000", "2026-12-01"),
            ("Beta121000", "2027-01-05"),
        ):
            self.post_ok(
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "400")), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def ladder(self, item_id: str, site: str) -> dict[str, str]:
        return {
            "item_id": item_id,
            "description": "extension ladder121000",
            "site": site,
            "basis": "days",
            "interval_days": "30",
        }

    def inspect(self, inspected: str) -> dict[str, str]:
        return {
            "inspection_date": inspected,
            "inspector": "Dana121000",
            "result": "pass",
            "notes": "",
        }

    def test_ladder_and_inspection_outside_site_life_refused(self) -> None:
        self.post_ok("/ladders", self.ladder("LD-121000", "Alpha121000"))
        self.post_ok("/ladders/1/inspect", self.inspect("2027-01-08"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished121000"},
        )
        self.refused(
            "/ladders/1/inspect",
            self.inspect("2027-01-09"),
            "Alpha121000",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(1,)])
        self.refused(
            "/ladders",
            self.ladder("LD-121001", "Alpha121000"),
            "Alpha121000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_items WHERE kind='ladder'"),
            [(1,)],
        )
        self.post_ok("/ladders", self.ladder("LD-121002", "Beta121000"))
        self.refused(
            "/ladders/2/inspect",
            self.inspect("2027-01-04"),
            "Beta121000",
            "2027-01-05",
        )
        self.post_ok("/ladders/2/inspect", self.inspect("2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_items WHERE kind='ladder'"),
            [(2,)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished121000"},
            "ladder inspection",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
