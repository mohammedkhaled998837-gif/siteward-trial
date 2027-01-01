"""QUEUE job30: equipment moved to another site, due follows it.

Hand first, today 2027-01-19: LD-2419 ladder at Alpha Yard2419,
interval 7 days, pass 2027-01-11 -> due 2027-01-18, 1 day overdue
on Today at Alpha. Move to Beta Yard2419 with reason: site Beta,
due still 2027-01-18, Today names it at Beta 1 day overdue.
Pass 2027-01-19 -> due 2027-01-26 and Today clears.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentMovedWd2419Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 19)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Move Co2419",
                "import_date_format": "DMY",
                "hours_grain": "site",
            },
        )
        for name in ("Alpha Yard2419", "Beta Yard2419"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2027-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.post_ok(
            "/equipment",
            {
                "item_id": "LD-2419",
                "kind": "ladder",
                "description": "ladder desc2419",
                "site": "Alpha Yard2419",
                "basis": "days",
                "interval_days": "7",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id='LD-2419'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-11",
                "inspector": "Dina2419",
                "result": "pass",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def test_due_follows_equipment_to_new_site(self) -> None:
        today = self.get_ok("/")
        self.assertIn("LD-2419", today)
        self.assertIn("Alpha Yard2419", today)
        self.assertIn("due 2027-01-18, 1 day overdue", today)
        form_page = self.get_ok("/equipment")
        self.assertIn("<option value='days' selected>", form_page)
        self.assertIn("name='interval_days' value='7'", form_page)
        self.assertIn("name='site' value='Alpha Yard2419'", form_page)
        self.post_ok(
            f"/equipment/{self.pk}/correct",
            {
                "basis": "days",
                "interval_days": "7",
                "site": "Beta Yard2419",
                "reason": "moved2419 to Beta crew",
            },
        )
        page = self.get_ok("/equipment")
        self.assertIn("Beta Yard2419", page)
        self.assertIn("next due: 2027-01-18", page)
        self.assertIn("moved2419", page)
        today = self.get_ok("/")
        self.assertIn("LD-2419", today)
        self.assertIn("Beta Yard2419", today)
        self.assertIn("due 2027-01-18, 1 day overdue", today)
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-19",
                "inspector": "Dina2419",
                "result": "pass",
                "notes": "",
            },
        )
        page = self.get_ok("/equipment")
        self.assertIn("next due: 2027-01-26", page)
        self.assertNotIn("LD-2419", self.get_ok("/"))


if __name__ == "__main__":
    unittest.main()
