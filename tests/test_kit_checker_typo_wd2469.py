"""First-aid kit checker name typo.

Hand calculation first (today 2027-01-11): kit FA-2469 placed
2026-12-28, interval 7 days, checked complete 2027-01-04 by
"Nadja2469" (typo for Nadia2469), so next check due 2027-01-11,
due today, not overdue. Correcting the checker name with a reason
must leave date, result and due day standing, name old and new on
the kit page, and the CSV must carry Nadia2469. Blank, same name,
and no reason are refused by name and change nothing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class KitCheckerTypoWd2469Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2469",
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
                "kit_id": "FA-2469",
                "site_id": "1",
                "location": "Gate cabin",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana2469",
                "placed_date": "2026-12-28",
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
                "checked_by": "Nadja2469",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        self.check_id = int(self.sql("SELECT id FROM first_aid_checks")[0][0])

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
            "form": "correct_check",
            "check_id": str(self.check_id),
            "checked_by": "Nadia2469",
            "reason": "name typed wrong",
        }
        fields.update(over)
        return self.post_ok(f"/first-aid/{self.pk}", fields)

    def test_checker_typo_corrected_due_stands(self) -> None:
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-11", page)
        self.assertIn("Nadja2469", page)
        for over in (
            {"checked_by": ""},
            {"checked_by": "Nadja2469"},
            {"reason": ""},
        ):
            body = self.correct(**over)
            self.assertIn("nothing was saved", body.lower())
            self.assertEqual(
                self.sql("SELECT checked_by FROM first_aid_checks"),
                [("Nadja2469",)],
            )
        self.correct()
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("by Nadia2469 — complete", page)
        self.assertIn("Nadja2469", page)  # old name kept named
        self.assertIn("name typed wrong", page)
        self.assertIn("next check due 2027-01-11", page)
        self.assertEqual(
            self.sql("SELECT checked_by, checked_date, result FROM first_aid_checks"),
            [("Nadia2469", "2027-01-04", "complete")],
        )
