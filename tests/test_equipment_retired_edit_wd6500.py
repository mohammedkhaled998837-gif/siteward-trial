"""Retired equipment: correction refused until restored.

Hand first, today 2027-01-11: HN-6500 registered kind "harnes",
description "fall arest harness6500", Alpha Yard6500, every 30
days, pass 2026-12-20 -> next due 2027-01-19, cleared 1.
Retiring it with reason "strap cut6500" then correcting the kind
and description must be refused naming the retirement; the
recorded words stand and no correction history is written.
After restoring, the same correction passes once, old words stay
named in history, and the due date and cleared count stand.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentRetiredEditWd6500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Retired Co6500",
                "import_date_format": "DMY",
                "hours_grain": "site",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard6500",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "HN-6500",
                "kind": "harnes",
                "description": "fall arest harness6500",
                "site": "Alpha Yard6500",
                "basis": "days",
                "interval_days": "30",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id='HN-6500'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-20",
                "inspector": "Dina6500",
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

    def test_retired_item_correction_refused_until_restored(self) -> None:
        page = self.get_ok("/equipment")
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)

        self.post_ok(f"/equipment/{self.pk}/retire", {"reason": "strap cut6500"})

        correction = {
            "kind": "harness",
            "description": "fall arrest harness6500",
            "basis": "days",
            "interval_days": "30",
            "site": "Alpha Yard6500",
            "reason": "kind6500 typed from the tag",
        }
        status, _h, body = self.c.post(f"/equipment/{self.pk}/correct", correction)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("retired", body)
        self.assertIn("strap cut6500", body)

        page = self.get_ok("/equipment")
        self.assertIn("fall arest harness6500", page)
        self.assertNotIn("fall arrest harness6500", page)
        self.assertNotIn("kind6500 typed from the tag", page)

        self.post_ok(f"/equipment/{self.pk}/restore", {"reason": "strap replaced6500"})
        self.post_ok(f"/equipment/{self.pk}/correct", correction)
        page = self.get_ok("/equipment")
        self.assertIn("fall arrest harness6500", page)
        self.assertIn("harnes", page)  # old word stays named in history
        self.assertIn("kind6500 typed from the tag", page)
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)
        csv_text = self.get_ok("/equipment.csv")
        self.assertIn("HN-6500,harness,fall arrest harness6500", csv_text)


if __name__ == "__main__":
    unittest.main()
