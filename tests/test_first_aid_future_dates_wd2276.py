"""First-aid kit placed/checked after today is refused by name.

Hand expectation first (today 2027-01-11, month closing):
- A kit placed 2027-01-12 -- tomorrow, the usual one-day typo --
  records a kit nobody has placed yet and, at a 7-day interval,
  sets its first check due 2027-01-19 instead of 2027-01-18.
  Refused naming placed_date and today, nothing saved.
- The same kit placed today, 2027-01-11, is accepted once.
- A check dated 2027-01-12 on it records a check nobody has
  done and pushes the next due date to 2027-01-19 instead of
  2027-01-18. Refused naming checked_date and today, nothing
  saved.
- A check dated today, 2027-01-11, is accepted once, due
  2027-01-18 (2027-01-11 + 7 days).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

KIT = {
    "kit_id": "FA-2027-01",
    "site_id": "1",
    "location": "Gate cabin",
    "contents": "bandages; gauze; gloves",
    "responsible": "Ana2276",
    "placed_date": "2027-01-11",
    "check_interval_days": "7",
    "notes": "",
}


class FirstAidFutureDatesWd2276Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Week Site2276",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def test_placed_and_checked_tomorrow_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/first-aid", {**KIT, "placed_date": "2027-01-12"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("placed_date 2027-01-12 is after today 2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_kits"), [(0,)])

        status, _h, body = self.c.post("/first-aid", KIT)
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT placed_date FROM first_aid_kits"),
            [("2027-01-11",)],
        )
        pk = int(self.sql("SELECT id FROM first_aid_kits")[0][0])

        check = {
            "form": "check",
            "checked_date": "2027-01-12",
            "checked_by": "Ana2276",
            "result": "complete",
            "missing_items": "",
            "notes": "",
        }
        status, _h, body = self.c.post(f"/first-aid/{pk}", check)
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("checked_date 2027-01-12 is after today 2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_checks"), [(0,)])

        status, _h, body = self.c.post(
            f"/first-aid/{pk}", {**check, "checked_date": "2027-01-11"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT checked_date FROM first_aid_checks"),
            [("2027-01-11",)],
        )
        status, _h, body = self.c.request("GET", "/first-aid")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2027-01-18", body)  # due: 2027-01-11 + 7 days
