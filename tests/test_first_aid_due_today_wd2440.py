"""First-aid kit check due today named on Today until checked.

Hand first, today 2027-01-11, entered interval 7 for all:
- FA-2440 complete check 2027-01-04 -> due 2027-01-11, due
  today, not overdue, must be named that morning.
- FA2-2440 complete check 2027-01-05 -> due 2027-01-12,
  not named.
- FA3-2440 complete check 2027-01-03 -> due 2027-01-10,
  1 day overdue, named as overdue.
- Complete check of FA-2440 on 2027-01-11 -> next due
  2027-01-18, card stops naming it, FA3-2440 stays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class FirstAidDueTodayWd2440Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha2440", **SITE})
        self.kit("FA-2440", "Ana2440", "2027-01-04")
        self.kit("FA2-2440", "Ben2440", "2027-01-05")
        self.kit("FA3-2440", "Cid2440", "2027-01-03")
        self.check("FA-2440", "2027-01-04")
        self.check("FA2-2440", "2027-01-05")
        self.check("FA3-2440", "2027-01-03")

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
                "location": "Gate cabin2440",
                "contents": "bandages; gauze; gloves",
                "responsible": responsible,
                "placed_date": placed,
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def check(self, kit_id: str, checked: str) -> None:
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
                "checked_by": "Checker2440",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def today_card(self) -> str:
        body = self.get_ok("/")
        # A check can have overdue, due-today and undated cards.
        title = "First-aid kits needing attention"
        cards = body.split(f"<h2>{title}</h2>")[1:]
        if not cards:
            self.assertIn(f"<li>{title}</li>", body)
        return "".join(card.split("</div>", 1)[0] for card in cards)

    def test_due_today_named_until_checked(self) -> None:
        card = self.today_card()
        for text in ("FA-2440", "Alpha2440", "Ana2440", "check due today 2027-01-11"):
            self.assertIn(text, card)
        self.assertLess(card.index("FA3-2440"), card.index("FA-2440"))
        self.assertIn("FA3-2440", card)
        self.assertIn("1 day overdue", card)
        self.assertNotIn("FA2-2440", card)
        # Reopening the app keeps the due-today kit named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("check due today 2027-01-11", self.today_card())
        # A complete check today clears only that kit.
        self.check("FA-2440", "2027-01-11")
        card = self.today_card()
        self.assertNotIn("FA-2440", card)
        self.assertIn("FA3-2440", card)
        body = self.get_ok("/first-aid")
        self.assertIn("2027-01-18", body)
