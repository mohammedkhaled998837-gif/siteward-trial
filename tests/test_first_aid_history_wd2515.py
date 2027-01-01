"""First-aid kit correction history names old values.

Hand calculation: today 2027-01-11, kit FA-2515 placed
2027-01-04, interval 7 days, complete check 2027-01-04, so
next check due 2027-01-11 (due today). Correcting location
Gate cabni2515 -> Gate cabin2515, contents guaze2515 ->
gauze2515 and responsible Oamr2515 -> Omar2515 moves only
the spellings; due date, status and the check stand, and a
second correction keeps the first one named.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidHistoryWd2515Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2515",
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
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-2515",
                "site_id": "1",
                "location": "Gate cabni2515",
                "contents": "bandages; guaze2515",
                "responsible": "Oamr2515",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM first_aid_kits")[0][0])
        self.post_ok(
            f"/first-aid/{self.pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Ana2515",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "location": "Gate cabin2515",
            "contents": "bandages; gauze2515",
            "responsible": "Omar2515",
            "check_interval_days": "7",
            "reason": "spelling on the kit card2515",
            "actor": "Lead2515",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/first-aid/{self.pk}", fields)

    def test_correction_history_names_old_values_and_stands(self) -> None:
        # Blank responsible and no reason refused, nothing stored.
        body = self.correct(responsible="")
        self.assertIn("responsible is empty", body)
        body = self.correct(reason="")
        self.assertIn("reason is empty", body)
        self.assertEqual(
            self.sql("SELECT location, responsible FROM first_aid_kits"),
            [("Gate cabni2515", "Oamr2515")],
        )

        self.correct()
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("Gate cabin2515", page)
        self.assertIn("Omar2515", page)
        self.assertIn("Gate cabni2515", page)  # old location named
        self.assertIn("guaze2515", page)  # old contents named
        self.assertIn("Oamr2515", page)  # old responsible named
        self.assertIn("spelling on the kit card2515", page)
        self.assertIn("next check due 2027-01-11", page)
        self.assertIn("due today", self.get_ok("/first-aid"))

        # Second correction keeps the first one named.
        self.correct(
            contents="bandages; gauze2515; gloves2515",
            reason="gloves added to the card2515",
        )
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("gloves2515", page)
        self.assertIn("Gate cabni2515", page)
        self.assertIn("Oamr2515", page)
        self.assertIn("next check due 2027-01-11", page)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["location"], "Gate cabin2515")
        self.assertEqual(row["responsible"], "Omar2515")
        self.assertEqual(row["next_due"], "2027-01-11")
        self.assertIn("Gate cabni2515", row["correction_note"])
        self.assertIn("Oamr2515", row["correction_note"])


if __name__ == "__main__":
    unittest.main()
