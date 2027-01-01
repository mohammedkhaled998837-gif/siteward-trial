"""First-aid kit/check withdraw and restore stay in history.

Hand calculation first (today 2027-01-11):
- FA-9400 placed 2026-12-28, interval 7, check complete
  2027-01-04 -> due 2027-01-11, overdue 0.
- Withdraw the check -> due 2027-01-04, overdue 7 days.
- Restore the check -> due 2027-01-11, overdue 0, both
  events named on the detail screen.
- Withdraw and restore the kit -> live, due unchanged, both
  events named on screen and in CSV correction_note.
- Withdraw the kit again -> all three kit events named.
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


class FirstAidWithdrawHistoryWd9400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Aid Site9400",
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
                "kit_id": "FA-9400",
                "site_id": "1",
                "location": "Gate cabin9400",
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana9400",
                "placed_date": "2026-12-28",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='FA-9400'")[0][0]
        )
        self.post_ok(
            f"/first-aid/{self.pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Ana9400",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        self.check_id = int(
            self.sql("SELECT id FROM first_aid_checks WHERE kit_pk=?", (self.pk,))[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def act(self, form: str, reason: str, actor: str, day: str) -> None:
        fields = {
            "form": form,
            "reason": reason,
            "actor": actor,
            "event_date": day,
        }
        if form.endswith("_check"):
            fields["check_id"] = str(self.check_id)
        self.post_ok(f"/first-aid/{self.pk}", fields)

    def test_withdraw_restore_history_kept(self) -> None:
        body = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-11", body)
        self.assertNotIn("overdue by", body)

        self.act("withdraw_check", "entered twice9400", "Mona9400", "2027-01-10")
        body = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-04", body)
        self.assertIn("overdue by 7 days", body)
        self.assertIn("entered twice9400", body)

        self.act("restore_check", "check sheet found9400", "Omar9400", "2027-01-11")
        body = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-11", body)
        self.assertNotIn("overdue by", body)
        for needle in (
            "entered twice9400",
            "Mona9400",
            "2027-01-10",
            "check sheet found9400",
            "Omar9400",
        ):
            self.assertIn(needle, body)

        self.act("withdraw", "duplicate kit9400", "Mona9400", "2027-01-10")
        body = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("withdrawn", body)
        self.assertIn("duplicate kit9400", body)

        self.act("restore", "only kit9400", "Omar9400", "2027-01-11")
        body = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-11", body)
        for needle in ("duplicate kit9400", "only kit9400", "Mona9400", "Omar9400"):
            self.assertIn(needle, body)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kit_id"], "FA-9400")
        self.assertEqual(rows[0]["next_due"], "2027-01-11")
        self.assertIn("duplicate kit9400", rows[0]["correction_note"])
        self.assertIn("only kit9400", rows[0]["correction_note"])

        self.act("withdraw", "wrong cabin9400", "Layla9400", "2027-01-11")
        body = self.get_ok(f"/first-aid/{self.pk}")
        for needle in ("duplicate kit9400", "only kit9400", "wrong cabin9400"):
            self.assertIn(needle, body)
