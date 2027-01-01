"""First-aid check date/result typo correction.

Hand calculation first (today 2027-01-11): kit FA-2310S20 placed
2026-12-28, interval 7 days. Check typed 2027-01-09 complete, so
next due 2027-01-16 and the kit looks fine. The real check was
2027-01-04 with gauze missing: due 2027-01-11, due today, and the
kit is incomplete. Correcting date, result and missing items on
the kit screen must move the due date and the incomplete flag,
name old -> new, and refuse future/before-placed/inconsistent/
blank/identical corrections changing nothing.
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


class FirstAidCheckCorrectionMain2310S20Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site2310S20",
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
                "kit_id": "FA-2310S20",
                "site_id": "1",
                "location": "Gate cabin",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana2310S20",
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
                "checked_date": "2027-01-09",
                "checked_by": "Nadia2310S20",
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
            "checked_by": "Nadia2310S20",
            "checked_date": "2027-01-04",
            "result": "missing",
            "missing_items": "gauze2310S20",
            "reason": "date and result typed wrong2310S20",
        }
        fields.update(over)
        return self.post_ok(f"/first-aid/{self.pk}", fields)

    def standing(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT checked_date, checked_by, result, missing_items "
            "FROM first_aid_checks"
        )

    def test_check_date_and_result_typo_corrected(self) -> None:
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-16", page)
        self.assertIn("name='checked_date'", page)
        for over in (
            {"checked_date": "2027-01-12"},
            {"checked_date": "2026-12-27"},
            {"missing_items": ""},
            {"result": "complete"},
            {"checked_date": ""},
            {
                "checked_date": "2027-01-09",
                "result": "complete",
                "missing_items": "",
            },
        ):
            body = self.correct(**over)
            self.assertIn("nothing was saved", body.lower(), over)
            self.assertEqual(
                self.standing(),
                [("2027-01-09", "Nadia2310S20", "complete", "")],
                over,
            )
        self.correct()
        self.assertEqual(
            self.standing(),
            [("2027-01-04", "Nadia2310S20", "missing", "gauze2310S20")],
        )
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-11", page)
        self.assertIn("2027-01-09 -&gt; 2027-01-04", page)
        self.assertIn("complete -&gt; missing", page)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["next_due"], "2027-01-11")
        self.assertEqual(rows[0]["status"], "incomplete")
        self.assertEqual(rows[0]["last_result"], "missing")
        self.assertEqual(rows[0]["missing_items"], "gauze2310S20")


if __name__ == "__main__":
    unittest.main()
