"""Mistyped first-aid kit ID correctable on its screen.

Hand calculation first (today 2027-01-11): site Alpha2310S47
opened 2026-12-01. Kit typed FA-2310S41 (label FA-2310S47),
placed 2026-12-28, interval 7 days, checked complete 2027-01-04,
so next due 2027-01-11 by hand. A second kit FA-2310S48 stands.
Correcting the ID must move the heading and CSV kit_id, keep the
due date, and name old -> new in history. Blank, already-recorded
(including respelled), and identical corrections are refused
changing nothing; an absent kit_id keeps the recorded ID, and
respelling the kit's own ID stands.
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


class FirstAidKitIdTypoMain2310S47Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S47",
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
        for kit_id, location in (
            ("FA-2310S41", "Gate cabin"),
            ("FA-2310S48", "Store cabin"),
        ):
            self.post_ok(
                "/first-aid",
                {
                    "kit_id": kit_id,
                    "site_id": "1",
                    "location": location,
                    "contents": "bandages; gauze; gloves",
                    "responsible": "Ana2310S47",
                    "placed_date": "2026-12-28",
                    "check_interval_days": "7",
                    "notes": "",
                },
            )
        self.pk = int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='FA-2310S41'")[0][0]
        )
        self.post_ok(
            f"/first-aid/{self.pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Nadia2310S47",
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
            "kit_id": "FA-2310S47",
            "site_id": "1",
            "location": "Gate cabin",
            "contents": "bandages; gauze; gloves",
            "responsible": "Ana2310S47",
            "placed_date": "2026-12-28",
            "check_interval_days": "7",
            "reason": "label on the box reads FA-2310S47",
            "actor": "Ana2310S47",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok(f"/first-aid/{self.pk}", fields)

    def standing(self) -> list[tuple[Any, ...]]:
        return self.sql(
            f"SELECT kit_id, correction_note FROM first_aid_kits WHERE id={self.pk}"
        )

    def test_kit_id_typo_corrected(self) -> None:
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("FA-2310S41 — first-aid kit", page)
        self.assertIn("next check due 2027-01-11", page)
        self.assertIn("name='kit_id'", page)
        for over, needle in (
            ({"kit_id": ""}, "kit_id"),
            ({"kit_id": "FA-2310S48"}, "already recorded"),
            ({"kit_id": "fa-2310s48"}, "FA-2310S48"),
            ({"kit_id": "FA-2310S41"}, "nothing to correct"),
        ):
            body = self.correct(**over)
            self.assertIn(needle, body, over)
            self.assertEqual(self.standing(), [("FA-2310S41", "")], over)
        self.correct()
        kit_id, note = self.standing()[0]
        self.assertEqual(kit_id, "FA-2310S47")
        self.assertIn("FA-2310S41 -> FA-2310S47", note)
        page = self.get_ok(f"/first-aid/{self.pk}")
        self.assertIn("FA-2310S47 — first-aid kit", page)
        self.assertIn("next check due 2027-01-11", page)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(
            sorted(r["kit_id"] for r in rows), ["FA-2310S47", "FA-2310S48"]
        )
        due = {r["kit_id"]: r["next_due"] for r in rows}
        self.assertEqual(due["FA-2310S47"], "2027-01-11")
        # Respelling the kit's own ID stands as a spelling fix.
        self.correct(kit_id="fa-2310s47", reason="label is lower case")
        self.assertEqual(self.standing()[0][0], "fa-2310s47")

    def test_absent_kit_id_keeps_recorded_id(self) -> None:
        fields = {
            "form": "correct",
            "site_id": "1",
            "location": "Gate cabin north",
            "contents": "bandages; gauze; gloves",
            "responsible": "Ana2310S47",
            "placed_date": "2026-12-28",
            "check_interval_days": "7",
            "reason": "location typed wrong2310S47",
            "actor": "Ana2310S47",
            "event_date": "2027-01-11",
        }
        self.post_ok(f"/first-aid/{self.pk}", fields)
        self.assertEqual(
            self.sql(f"SELECT kit_id, location FROM first_aid_kits WHERE id={self.pk}"),
            [("FA-2310S41", "Gate cabin north")],
        )


if __name__ == "__main__":
    unittest.main()
