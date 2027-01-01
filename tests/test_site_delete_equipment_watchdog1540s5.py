"""Deleting a site must not orphan equipment naming it as text.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha1540S5 opened 2026-12-01, no site_id records.
- Ladder EQ-1540S5A site text "Alpha1540S5", days basis 30.
- Harness EQ-1540S5B site text respelled "alpha1540s5", days 30.
  Equipment items naming the site: 2, so deleting Alpha1540S5 is
  refused naming 2 equipment item(s); the site and both items
  stand. Renaming a site already carries these items, so the
  name is a real tie, not a label.
- Control site Beta1540S5 opened 2026-12-01 with no records:
  deleting it stands and Beta is gone, Alpha untouched.
- Control item EQ-1540S5C at free-text "Yard1540S5" (no such
  site) stands as before and blocks no delete.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteDeleteEquipmentWatchdog1540S5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Delete Co1540S5",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Alpha1540S5", "Beta1540S5"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.alpha = self.sql("SELECT id FROM sites WHERE name='Alpha1540S5'")[0][0]
        self.beta = self.sql("SELECT id FROM sites WHERE name='Beta1540S5'")[0][0]
        self.add_item("EQ-1540S5A", "ladder", "Alpha1540S5")
        self.add_item("EQ-1540S5B", "harness", "alpha1540s5")
        self.add_item("EQ-1540S5C", "ladder", "Yard1540S5")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(3,)])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def add_item(self, item_id: str, kind: str, site: str) -> None:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
                "description": f"{kind}1540s5",
                "site": site,
                "basis": "days",
                "interval_days": "30",
            },
        )

    def test_site_with_equipment_is_not_deleted(self) -> None:
        status, _h, body = self.c.post(f"/sites/{self.alpha}/delete", {})
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("2 equipment item(s)", body)
        self.assertIn("cannot be deleted", body)
        self.assertEqual(
            self.sql("SELECT name FROM sites ORDER BY name"),
            [("Alpha1540S5",), ("Beta1540S5",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(3,)])

        # Control: a site with no records at all still deletes.
        status, _h, body = self.c.post(f"/sites/{self.beta}/delete", {})
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT name FROM sites"), [("Alpha1540S5",)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(3,)])


if __name__ == "__main__":
    unittest.main()
