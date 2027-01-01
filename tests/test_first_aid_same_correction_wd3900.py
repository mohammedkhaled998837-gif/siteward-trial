"""First-aid kit correction with recorded values refused.

Hand calculation: today 2027-01-11, kit FA-3900 placed
2027-01-04, entered interval 7 days, complete check
2027-01-04, so next check due 2027-01-11 (due today).
Submitting every recorded value (interval written 07) must
be refused naming the kit and write no history. A real
location correction writes one history entry, and
resubmitting it is refused with history still one entry.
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


class FirstAidSameCorrectionWd3900Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site3900",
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
                "kit_id": "FA-3900",
                "site_id": "1",
                "location": "Gate cabni3900",
                "contents": "bandages; gauze3900",
                "responsible": "Omar3900",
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
                "checked_by": "Ana3900",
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

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "location": "Gate cabni3900",
            "contents": "bandages; gauze3900",
            "responsible": "Omar3900",
            "check_interval_days": "07",
            "reason": "card checked3900",
            "actor": "Lead3900",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/first-aid/{self.pk}", fields)
        return status, str(body)

    def test_recorded_values_refused_history_stands(self) -> None:
        _status, body = self.correct()
        self.assertIn("FA-3900 already stands with these values", body)
        self.assertEqual(
            self.sql("SELECT location, correction_note FROM first_aid_kits"),
            [("Gate cabni3900", "")],
        )
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("next check due 2027-01-11", page)
        self.assertIn("due today", self.get_ok("/first-aid"))

        status, _body = self.correct(
            location="Gate cabin3900",
            check_interval_days="7",
            reason="spelling on the kit card3900",
        )
        self.assertTrue(status.startswith("303"), status)
        note = str(self.sql("SELECT correction_note FROM first_aid_kits")[0][0])
        self.assertIn("Gate cabni3900 -> Gate cabin3900", note)
        self.assertEqual(note.count("spelling on the kit card3900"), 1)

        _status, body = self.correct(
            location="Gate cabin3900",
            check_interval_days="7",
            reason="spelling on the kit card3900",
        )
        self.assertIn("FA-3900 already stands with these values", body)
        self.assertEqual(
            self.sql("SELECT location, correction_note FROM first_aid_kits"),
            [("Gate cabin3900", note)],
        )
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["next_due"], "2027-01-11")
        self.assertEqual(rows[0]["correction_note"], note)


if __name__ == "__main__":
    unittest.main()
