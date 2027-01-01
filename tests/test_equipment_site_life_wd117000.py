"""Equipment registered or inspected outside site life refused (wd117000).

Hand calculation first (today 2027-01-11): Alpha117000 opened
2026-12-01, Beta117000 opened 2027-01-05. Register EQ-117000
(harness, site Alpha117000, days basis 30): items 1. Pass inspection
2027-01-08 stands: inspections 1, next due 2027-02-07. Close
Alpha117000 2027-01-08. An inspection dated 2027-01-09 is after
closure: refused naming Alpha117000 and 2027-01-08, inspections
stay 1. Registering EQ-117001 at Alpha117000 today is refused the
same way, items stay 1; a ladder LD-117001 through the ladders door
is refused the same way, items stay 1. Register EQ-117003 at
Beta117000 today stands (items 2). An inspection dated 2027-01-04,
before Beta117000 opened, is refused naming Beta117000 and
2027-01-05, inspections stay 1. Pass inspection 2027-01-09 stands:
inspections 2, due 2027-02-08. Closing Beta117000 at 2027-01-08
would strand that inspection, so closure is refused naming the
equipment inspection and 2027-01-09 and Beta117000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentSiteLifeWd117000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha117000", "2026-12-01"),
            ("Beta117000", "2027-01-05"),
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
        self.assertNotIn("303", status[:3])
        for needle in needles:
            self.assertIn(needle, body)

    def item(self, item_id: str, site: str) -> dict[str, str]:
        return {
            "item_id": item_id,
            "kind": "harness",
            "description": f"harness{item_id}",
            "site": site,
            "basis": "days",
            "interval_days": "30",
        }

    def inspect_fields(self, inspected: str) -> dict[str, str]:
        return {
            "inspection_date": inspected,
            "inspector": "Omar117000",
            "result": "pass",
            "notes": "",
        }

    def pk(self, item_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM equipment_items WHERE item_id='{item_id}'")[0][0]
        )

    def test_equipment_outside_site_life_refused(self) -> None:
        self.post_ok("/equipment", self.item("EQ-117000", "Alpha117000"))
        self.post_ok(
            f"/equipment/{self.pk('EQ-117000')}/inspect",
            self.inspect_fields("2027-01-08"),
        )
        _s, _h, page = self.c.request("GET", "/equipment")
        self.assertIn("2027-02-07", str(page))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished117000"},
        )
        self.refused(
            f"/equipment/{self.pk('EQ-117000')}/inspect",
            self.inspect_fields("2027-01-09"),
            "Alpha117000",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(1,)])
        self.refused(
            "/equipment",
            self.item("EQ-117001", "Alpha117000"),
            "Alpha117000",
            "2027-01-08",
        )
        ladder = self.item("LD-117001", "Alpha117000")
        self.refused("/ladders", ladder, "Alpha117000", "2027-01-08")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(1,)])
        self.post_ok("/equipment", self.item("EQ-117003", "Beta117000"))
        self.refused(
            f"/equipment/{self.pk('EQ-117003')}/inspect",
            self.inspect_fields("2027-01-04"),
            "Beta117000",
            "2027-01-05",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(1,)])
        self.post_ok(
            f"/equipment/{self.pk('EQ-117003')}/inspect",
            self.inspect_fields("2027-01-09"),
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(2,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(2,)])
        _s, _h, page = self.c.request("GET", "/equipment")
        self.assertIn("2027-02-08", str(page))
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished117000"},
            "equipment inspection",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
