"""Renaming a site carries its equipment register with it.

Hand calculation first (today pinned 2027-01-11):
- Site Alpha0945P7 opened 2026-12-01. Ladder EQ-0945P7 there,
  days basis 30, pass inspection 2027-01-05: next due
  2027-01-05 + 30 days = 2027-02-04. Items 1, inspections 1.
- Ladder EQ-0945P7B with site typed respelled "alpha0945p7",
  days basis 30, no inspection. Items 2, inspections 1.
- Rename Alpha0945P7 to "Alpha0945P7 North": both items' site
  text becomes "Alpha0945P7 North"; counts stay 2 and 1.
- Close "Alpha0945P7 North" dated 2027-01-08 stands (the only
  inspection, 2027-01-05, is inside the site's life).
- Inspecting EQ-0945P7 dated 2027-01-10 is refused naming
  Alpha0945P7 North and closure 2027-01-08; inspections stay 1.
- Control: Beta0945P7 opened 2026-12-01, ladder EQ-0945P7C,
  pass 2027-01-05 (due 2027-02-04). Rename to "Beta0945P7
  North", site stays open: the item follows the rename and an
  inspection dated 2027-01-10 stands; Beta inspections 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SiteRenameEquipmentWatchdog0945P7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Rename Co0945P7",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Alpha0945P7", "Beta0945P7"):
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
        self.alpha = self.sql("SELECT id FROM sites WHERE name='Alpha0945P7'")[0][0]
        self.beta = self.sql("SELECT id FROM sites WHERE name='Beta0945P7'")[0][0]
        self.eq = self.add_ladder("EQ-0945P7", "Alpha0945P7")
        self.add_ladder("EQ-0945P7B", "alpha0945p7")
        self.eq_beta = self.add_ladder("EQ-0945P7C", "Beta0945P7")
        self.inspect_ok(self.eq, "2027-01-05")
        self.inspect_ok(self.eq_beta, "2027-01-05")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(3,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_inspections"), [(2,)])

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

    def add_ladder(self, item_id: str, site: str) -> object:
        self.post_ok(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "ladder",
                "description": "ladder0945p7",
                "site": site,
                "basis": "days",
                "interval_days": "30",
            },
        )
        return self.sql(f"SELECT id FROM equipment_items WHERE item_id='{item_id}'")[0][
            0
        ]

    def inspect_ok(self, pk: object, when: str) -> None:
        self.post_ok(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Mona0945P7",
                "result": "pass",
                "notes": "",
            },
        )

    def rename(self, site_id: object, new_name: str) -> None:
        status, _h, body = self.c.post(
            f"/sites/{site_id}",
            {
                "name": new_name,
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def test_rename_carries_equipment_and_closure_still_binds(self) -> None:
        self.rename(self.alpha, "Alpha0945P7 North")
        self.assertEqual(
            self.sql(
                "SELECT item_id, site FROM equipment_items "
                "WHERE item_id IN ('EQ-0945P7','EQ-0945P7B') ORDER BY item_id"
            ),
            [
                ("EQ-0945P7", "Alpha0945P7 North"),
                ("EQ-0945P7B", "Alpha0945P7 North"),
            ],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM equipment_items"), [(3,)])

        self.post_ok(
            f"/sites/{self.alpha}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0945p7"},
        )
        self.assertEqual(
            self.sql(f"SELECT closed_date FROM sites WHERE id={self.alpha}"),
            [("2027-01-08",)],
        )

        status, _h, body = self.c.post(
            f"/equipment/{self.eq}/inspect",
            {
                "inspection_date": "2027-01-10",
                "inspector": "Mona0945P7",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0945P7 North", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                f"SELECT COUNT(*) FROM equipment_inspections WHERE item_id={self.eq}"
            ),
            [(1,)],
        )

        # Control: an open renamed site still takes inspections.
        self.rename(self.beta, "Beta0945P7 North")
        self.assertEqual(
            self.sql("SELECT site FROM equipment_items WHERE item_id='EQ-0945P7C'"),
            [("Beta0945P7 North",)],
        )
        self.inspect_ok(self.eq_beta, "2027-01-10")
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_inspections "
                f"WHERE item_id={self.eq_beta}"
            ),
            [(2,)],
        )


if __name__ == "__main__":
    unittest.main()
