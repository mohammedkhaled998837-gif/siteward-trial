"""First-aid kits needing attention stay named on Today.

Hand first, today 2027-01-11, site Alpha opened 2026-11-02:
- FA-2347 placed 2027-01-01 interval 7, complete check
  2027-01-02 -> due 2027-01-09, overdue 2 days.
- FA2-2347 placed 2027-01-01 interval 7, missing check
  2027-01-10 (gauze) -> incomplete, due 2027-01-17.
- FA3-2347 placed 2027-01-10, complete 2027-01-11 -> due
  2027-01-18, absent from the card.
Complete checks for the first two on 2027-01-11 clear the card.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class FirstAidMorningWd2347Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha", **SITE})
        self.kit("FA-2347", "Ana2347", "2027-01-01")
        self.kit("FA2-2347", "Ben2347", "2027-01-01")
        self.kit("FA3-2347", "Cleo2347", "2027-01-10")
        self.check("FA-2347", "2027-01-02", "complete", "")
        self.check("FA2-2347", "2027-01-10", "missing", "gauze2347")
        self.check("FA3-2347", "2027-01-11", "complete", "")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def kit(self, kit_id: str, responsible: str, placed: str) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": "1",
                "location": "Gate cabin2347",
                "contents": "bandages; gauze; gloves",
                "responsible": responsible,
                "placed_date": placed,
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def check(self, kit_id: str, checked: str, result: str, missing: str) -> None:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM first_aid_kits WHERE kit_id=?", (kit_id,)
        ).fetchone()
        conn.close()
        self.post_ok(
            f"/first-aid/{int(row[0])}",
            {
                "form": "check",
                "checked_date": checked,
                "checked_by": "Checker2347",
                "result": result,
                "missing_items": missing,
                "notes": "",
            },
        )

    def today_card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        # A check can have overdue, due-today and undated cards.
        title = "First-aid kits needing attention"
        cards = body.split(f"<h2>{title}</h2>")[1:]
        if not cards:
            self.assertIn(f"<li>{title}</li>", body)
        return "".join(card.split("</div>", 1)[0] for card in cards)

    def test_overdue_and_incomplete_named_until_complete(self) -> None:
        card = self.today_card()
        for text in (
            "FA-2347",
            "Alpha",
            "Ana2347",
            "2027-01-09",
            "2 days overdue",
            "FA2-2347",
            "Ben2347",
            "incomplete",
            "gauze2347",
        ):
            self.assertIn(text, card)
        self.assertLess(card.index("FA-2347"), card.index("FA2-2347"))
        self.assertNotIn("FA3-2347", card)
        # Reopening the app keeps both named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("FA-2347", self.today_card())
        self.check("FA-2347", "2027-01-11", "complete", "")
        self.check("FA2-2347", "2027-01-11", "complete", "")
        card = self.today_card()
        self.assertNotIn("FA-2347", card)
        self.assertNotIn("FA2-2347", card)
