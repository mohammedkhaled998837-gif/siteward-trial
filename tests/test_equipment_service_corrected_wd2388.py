"""Equipment interval corrected earlier into overdue (QUEUE job30).

Hand first, today 2027-01-11:
- EQ-2388 grinder days/30, pass 2026-12-20 -> due 2027-01-19,
  cleared, absent from the Today due card.
- EQ2-2388 grinder days/30, pass 2027-01-10 -> due 2027-02-09.
- Correct EQ-2388 interval 30 -> 14 with reason: due becomes
  2026-12-20 + 14 = 2027-01-03, 8 days overdue, named on Today;
  EQ2-2388 absent; pass date 2026-12-20 and correction reason
  named on the equipment page.
- Pass 2027-01-11 clears only EQ-2388; next due 2027-01-25.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentServiceCorrectedWd2388Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(
        self, query: str, params: tuple[object, ...] = ()
    ) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def add_item(self, item_id: str, interval: str) -> int:
        status, _h, body = self.c.post(
            "/equipment",
            {
                "item_id": item_id,
                "kind": "grinder2388",
                "description": "grinder desc2388",
                "site": "Alpha Yard2388",
                "basis": "days",
                "interval_days": interval,
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def inspect(self, pk: int, when: str) -> None:
        status, _h, body = self.c.post(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Dina2388",
                "result": "pass",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def due_card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find("Equipment inspections due")
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def equipment_page(self) -> str:
        status, _h, body = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_interval_corrected_earlier_named_until_service(self) -> None:
        eq = self.add_item("EQ-2388", "30")
        eq2 = self.add_item("EQ2-2388", "30")
        self.inspect(eq, "2026-12-20")
        self.inspect(eq2, "2027-01-10")

        card = self.due_card()
        self.assertNotIn("EQ-2388", card)
        self.assertNotIn("EQ2-2388", card)
        self.assertIn("2027-01-19", self.equipment_page())

        status, _h, body = self.c.post(
            f"/equipment/{eq}/correct",
            {
                "basis": "days",
                "interval_days": "14",
                "site": "Alpha Yard2388",
                "reason": "manual2388 says 14 days",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

        card = self.due_card()
        self.assertIn("EQ-2388", card)
        self.assertIn("2027-01-03", card)
        self.assertIn("8 days overdue", card)
        self.assertNotIn("EQ2-2388", card)
        # Reopening keeps it; history dates exact.
        self.assertIn("EQ-2388", self.due_card())
        page = self.equipment_page()
        self.assertIn("2026-12-20", page)
        self.assertIn("manual2388 says 14 days", page)
        self.assertIn("2027-01-03", page)

        self.inspect(eq, "2027-01-11")
        card = self.due_card()
        self.assertNotIn("EQ-2388", card)
        self.assertNotIn("EQ2-2388", card)
        self.assertIn("2027-01-25", self.equipment_page())


if __name__ == "__main__":
    unittest.main()
