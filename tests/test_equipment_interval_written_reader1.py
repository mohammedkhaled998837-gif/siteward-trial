"""Equipment inspection interval written digits (reader round 18).

Hand expectation: interval_days is a whole number from 1 to 36500.
- 5000 zeros before 30 is the number 30: the item registers with
  interval_days stored as 30.
- Arabic-Indic 30 is also 30: stored as 30.
- 5000 nines is past 36500: refused by name, nothing saved.
- Superscript two is not a decimal number: refused by name,
  nothing saved (not a 500 page).
- Arabic-Indic zero is zero, below 1: refused by name.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentIntervalWrittenTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_item(self, item_id: str, interval: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "harness",
                "description": "",
                "site": "Yard",
                "basis": "days",
                "interval_days": interval,
            },
        )
        return status, str(body)

    def items(self) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT item_id, interval_days FROM equipment_items ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_written_interval_read_or_refused_by_name(self) -> None:
        for item_id, interval in (
            ("H-HUGE", "9" * 5000),
            ("H-SUPER", "²"),
            ("H-ZERO", "٠"),
        ):
            status, body = self.post_item(item_id, interval)
            self.assertTrue(status.startswith("400"), (item_id, status, body[-400:]))
            self.assertIn("from 1 to 36500", body)
        self.assertEqual(self.items(), [])

        status, body = self.post_item("H-PADDED", "0" * 5000 + "30")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.post_item("H-ARABIC", "٣٠")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.items(), [("H-PADDED", "30"), ("H-ARABIC", "30")])
