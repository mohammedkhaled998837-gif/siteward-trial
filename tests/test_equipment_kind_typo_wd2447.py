"""wd2447: equipment kind/description typo corrected from the screen.

Hand first, today 2027-01-11: HN-2447 registered kind "harnes",
description "fall arest harness2447", Alpha Yard2447, every 30 days,
pass 2026-12-20 -> next due 2027-01-19, cleared 1. Correcting the
kind to "harness" and the description to "fall arrest harness2447"
with a written reason names the old words and the reason in the
correction history, screen and CSV carry the corrected words, and
the due date and cleared count do not move. Blank kind or no reason
is refused by name and nothing changes.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentKindTypoWd2447Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Kind Co2447",
                "import_date_format": "DMY",
                "hours_grain": "site",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2447",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "HN-2447",
                "kind": "harnes",
                "description": "fall arest harness2447",
                "site": "Alpha Yard2447",
                "basis": "days",
                "interval_days": "30",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id='HN-2447'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-20",
                "inspector": "Dina2447",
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

    def test_kind_and_description_typo_corrected(self) -> None:
        page = self.get_ok("/equipment")
        self.assertIn("harnes", page)
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)
        self.post_ok(
            f"/equipment/{self.pk}/correct",
            {
                "kind": "harness",
                "description": "fall arrest harness2447",
                "basis": "days",
                "interval_days": "30",
                "site": "Alpha Yard2447",
                "reason": "kind2447 typed from the tag",
            },
        )
        page = self.get_ok("/equipment")
        self.assertIn("harness", page)
        self.assertIn("fall arrest harness2447", page)
        self.assertIn("harnes", page)  # old word stays named in history
        self.assertIn("kind2447 typed from the tag", page)
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)
        csv_text = self.get_ok("/equipment.csv")
        self.assertIn("HN-2447,harness,fall arrest harness2447", csv_text)
        # Blank kind and missing reason are refused, nothing changes.
        for fields in (
            {
                "kind": "",
                "description": "fall arrest harness2447",
                "basis": "days",
                "interval_days": "30",
                "site": "Alpha Yard2447",
                "reason": "blank kind2447",
            },
            {
                "kind": "harness",
                "description": "fall arrest harness2447",
                "basis": "days",
                "interval_days": "30",
                "site": "Alpha Yard2447",
                "reason": "",
            },
        ):
            status, _h, body = self.c.post(f"/equipment/{self.pk}/correct", fields)
            self.assertTrue(status.startswith("400"), (status, body[-400:]))
        page = self.get_ok("/equipment")
        self.assertIn("fall arrest harness2447", page)
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)


if __name__ == "__main__":
    unittest.main()
