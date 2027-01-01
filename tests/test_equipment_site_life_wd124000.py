"""Equipment registered or inspected outside site life refused by name.

Hand calculation first (today 2027-01-11, registration day):
Alpha124000 opened 2026-12-01. EQ-124000 registered there stands
(live 1), its 2027-01-08 inspection stands (inspections 1), then
Alpha124000 closes 2027-01-08. An inspection dated 2027-01-09 is
after closure: refused naming Alpha124000 and 2027-01-08,
inspections stay 1; registering EQ-121001 at Alpha124000 today is
refused naming the closure, live stays 1. Beta124000 opened
2027-01-05: EQ-121002 registered stands (live 2), an inspection
dated 2027-01-04 is before opening and refused naming Beta124000
and 2027-01-05, and a 2027-01-09 inspection stands (inspections
2). Closing Beta124000 at 2027-01-08 would strand that inspection,
so closure is refused naming the equipment inspection and Beta124000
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


class EquipmentSiteLifeWd124000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha124000", "2026-12-01"),
            ("Beta124000", "2027-01-05"),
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

    def item(self, item_id: str, site: str) -> dict[str, str]:
        return {
            "item_id": item_id,
            "kind": "harness",
            "description": "harness124000",
            "site": site,
            "basis": "days",
            "interval_days": "30",
        }

    def inspect(self, inspected: str) -> dict[str, str]:
        return {
            "inspection_date": inspected,
            "inspector": "Dana124000",
            "result": "pass",
            "notes": "",
        }

    def test_item_and_inspection_outside_site_life_refused(self) -> None:
        self.post_ok("/equipment", self.item("EQ-124000", "Alpha124000"))
        self.post_ok("/equipment/1/inspect", self.inspect("2027-01-08"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished124000"},
        )
        self.refused(
            "/equipment/1/inspect",
            self.inspect("2027-01-09"),
            "Alpha124000",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(1,)])
        self.refused(
            "/equipment",
            self.item("EQ-121001", "Alpha124000"),
            "Alpha124000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_items WHERE kind='harness'"),
            [(1,)],
        )
        self.post_ok("/equipment", self.item("EQ-121002", "Beta124000"))
        self.refused(
            "/equipment/2/inspect",
            self.inspect("2027-01-04"),
            "Beta124000",
            "2027-01-05",
        )
        self.post_ok("/equipment/2/inspect", self.inspect("2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_items WHERE kind='harness'"),
            [(2,)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished124000"},
            "equipment inspection",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])
        # Importing an item at the closed site is refused the same way.
        status, _h, body = self.c.post(
            "/equipment/import",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "equipment.csv",
                    (
                        b"item_id,kind,description,site,basis,interval_days\n"
                        b"EQ-124003,harness,harness124000,Alpha124000,days,30\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "400")), (status, body[-400:]))
        self.assertIn("Alpha124000", body)
        self.assertIn("0 imported", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_items WHERE kind='harness'"),
            [(2,)],
        )


if __name__ == "__main__":
    unittest.main()
