"""First-aid kit used, shortage named until restock recorded.

Hand first, today 2027-01-11:
- FA-2405 placed 2027-01-04, entered interval 7, complete
  check 2027-01-04 -> next due 2027-01-11.
- Kit used 2027-01-09; check that day missing bandages2405:
  incomplete, shortage named on Today, next due
  2027-01-09 + 7 = 2027-01-16, so not overdue.
- FA2-2405 complete-checked 2027-01-11: not named.
- Restock as complete check 2027-01-11: incomplete clears,
  next due 2027-01-18, Today stops naming FA-2405, counts
  live 2, incomplete 0, overdue 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class FirstAidRestockWd2405Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha2405", **SITE})
        self.kit("FA-2405", "Ana2405", "2027-01-04")
        self.kit("FA2-2405", "Ben2405", "2027-01-04")
        self.check("FA-2405", "2027-01-04", "complete", "")
        self.check("FA-2405", "2027-01-09", "missing", "bandages2405")
        self.check("FA2-2405", "2027-01-11", "complete", "")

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
                "location": "Gate cabin2405",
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
                "checked_by": "Checker2405",
                "result": result,
                "missing_items": missing,
                "notes": "",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def today_card(self) -> str:
        body = self.get_ok("/")
        start = body.find("First-aid kits needing attention")
        self.assertNotEqual(start, -1, body[-2000:])
        return body[start : body.find("</div>", start)]

    def test_shortage_named_until_restock(self) -> None:
        card = self.today_card()
        for text in ("FA-2405", "Alpha2405", "Ana2405", "incomplete", "bandages2405"):
            self.assertIn(text, card)
        self.assertNotIn("days overdue", card)
        self.assertNotIn("FA2-2405", card)
        body = self.get_ok("/first-aid")
        self.assertIn("incomplete: 1", body)
        self.assertIn("2027-01-16", body)
        # Reopening the app keeps the shortage named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("bandages2405", self.today_card())
        # Restock recorded as a complete check clears it.
        self.check("FA-2405", "2027-01-11", "complete", "")
        card = self.today_card()
        self.assertNotIn("FA-2405", card)
        body = self.get_ok("/first-aid")
        self.assertIn("incomplete: 0", body)
        self.assertIn("overdue checks: 0", body)
        self.assertIn("2027-01-18", body)
        csv_body = self.get_ok("/first-aid.csv")
        self.assertIn("FA-2405", csv_body)
        self.assertIn("2027-01-18", csv_body)
