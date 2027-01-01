"""Equipment inspection due (not failed) stays named on Today.

Hand first, today 2027-01-11:
- H-2349 harness days/7, pass 2027-01-02 -> due 2027-01-09,
  2 days overdue.
- L-2349 ladder each_use, pass 2027-01-10 -> due before next use.
- N-2349 harness days/30, never inspected -> before first use.
- C-2349 harness days/30, pass 2027-01-10 -> due 2027-02-09,
  cleared, absent from the due card.
- F-2349 harness fail 2027-01-10 -> out-of-service card only,
  not repeated in the due card.
A passing inspection today clears H/L/N from the due card.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentDueMorningWd2349Tests(unittest.TestCase):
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

    def add_item(self, item_id: str, kind: str, basis: str, interval: str = "") -> int:
        status, _h, body = self.c.post(
            "/equipment",
            {
                "item_id": item_id,
                "kind": kind,
                "description": kind + " desc",
                "site": "Eq Site2349",
                "basis": basis,
                "interval_days": interval,
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        return int(
            self.sql("SELECT id FROM equipment_items WHERE item_id=?", (item_id,))[0][0]
        )

    def inspect(self, pk: int, when: str, result: str) -> None:
        status, _h, body = self.c.post(
            f"/equipment/{pk}/inspect",
            {
                "inspection_date": when,
                "inspector": "Dina2349",
                "result": result,
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def due_card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        # A check can have overdue, due-today and undated cards.
        title = "Equipment inspections due"
        cards = body.split(f"<h2>{title}</h2>")[1:]
        if not cards:
            self.assertIn(f"<li>{title}</li>", body)
        return "".join(card.split("</div>", 1)[0] for card in cards)

    def test_due_items_named_on_today_until_pass(self) -> None:
        h = self.add_item("H-2349", "harness", "days", "7")
        lad = self.add_item("L-2349", "ladder", "each_use")
        never = self.add_item("N-2349", "harness", "days", "30")
        cleared = self.add_item("C-2349", "harness", "days", "30")
        failed = self.add_item("F-2349", "harness", "days", "30")
        self.inspect(h, "2027-01-02", "pass")
        self.inspect(lad, "2027-01-10", "pass")
        self.inspect(cleared, "2027-01-10", "pass")
        self.inspect(failed, "2027-01-10", "fail")

        card = self.due_card()
        self.assertIn("H-2349", card)
        self.assertIn("2027-01-09", card)
        self.assertIn("2 days overdue", card)
        self.assertLess(card.index("H-2349"), card.index("L-2349"))
        self.assertIn("L-2349", card)
        self.assertIn("before next use", card)
        self.assertIn("N-2349", card)
        self.assertIn("before first use", card)
        self.assertNotIn("C-2349", card)
        self.assertNotIn("F-2349", card)

        # Reopening keeps them; only a pass today clears each.
        self.assertIn("H-2349", self.due_card())
        for pk in (h, lad, never):
            self.inspect(pk, "2027-01-11", "pass")
        card = self.due_card()
        self.assertNotIn("H-2349", card)
        self.assertNotIn("L-2349", card)
        self.assertNotIn("N-2349", card)


if __name__ == "__main__":
    unittest.main()
