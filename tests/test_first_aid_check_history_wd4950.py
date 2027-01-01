"""First-aid check correction history keeps every correction.

Hand calculation: today 2027-01-11, kit FA-4950 placed
2027-01-04, entered interval 7 days, complete check
2027-01-04 by Anaa4950, so next check due 2027-01-11 (due
today). Correcting the checker twice must keep both old -> new
entries named on the kit screen; the first recorded name is
never erased by the second correction. Due date stands.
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


class FirstAidCheckHistoryWd4950Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site4950",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-4950",
                "site_id": "1",
                "location": "Gate cabin4950",
                "contents": "bandages; gauze4950",
                "responsible": "Omar4950",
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
                "checked_by": "Anaa4950",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        self.check_pk = int(self.sql("SELECT id FROM first_aid_checks")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct_checker(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_check",
            "check_id": str(self.check_pk),
            "checked_by": "Ana4950",
            "reason": "checker typed with a double a4950",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/first-aid/{self.pk}", fields)
        return status, str(body)

    def test_second_correction_keeps_first(self) -> None:
        status, _body = self.correct_checker()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("checker Anaa4950 -&gt; Ana4950", page)
        self.assertIn("next check due 2027-01-11", page)

        status, _body = self.correct_checker(
            checked_by="Ana Adel4950", reason="full name on the roster4950"
        )
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("checker Anaa4950 -&gt; Ana4950", page)
        self.assertIn("checker Ana4950 -&gt; Ana Adel4950", page)
        self.assertIn("next check due 2027-01-11", page)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["next_due"], "2027-01-11")
        self.assertEqual(rows[0]["status"], "live")
        self.assertIn("due today", self.get_ok("/first-aid"))

        _status, body = self.correct_checker(
            checked_by="Ana Adel4950", reason="full name on the roster4950"
        )
        self.assertIn("already the checker", body)
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertEqual(page.count("full name on the roster4950"), 1)

        _status, body = self.correct_checker(checked_by="", reason="")
        self.assertIn("checked_by is empty", body)
        self.assertIn("reason is empty", body)
        self.assertEqual(
            self.sql("SELECT checked_by FROM first_aid_checks"),
            [("Ana Adel4950",)],
        )


if __name__ == "__main__":
    unittest.main()
