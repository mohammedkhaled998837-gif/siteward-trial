"""Fall area/check correction resubmitted unchanged: refused.

Hand calculation first (today 2027-01-11, entered interval 7):
FA-3500 opened 2027-01-01, check FC-3500 ready 2027-01-04 by
Danna3500 -> next due 2027-01-11, check due today, overdue 0,
live areas 1. Location written "Roof egde3500 north",
corrected to "Roof edge3500 north" with a reason: one
correction note, due stands. Resubmitting that identical area
form, and the check form with its recorded date/by/result/
findings, must each be refused by name and write no
"no field changed" history. A real competent-person spelling
Danna3500 -> Dana3500 afterwards still goes through.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallSameCorrectionWd3500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard3500",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FA-3500",
                "site_id": "1",
                "location": "Roof egde3500 north",
                "protection_system": "guardrail system",
                "competent_person": "Danna3500",
                "check_interval_days": "7",
                "opened_date": "2027-01-01",
                "notes": "",
            },
        )
        self.post_ok(
            f"/fall-board/{self.pk()}/check",
            {
                "check_id": "FC-3500",
                "checked_date": "2027-01-04",
                "checked_by": "Danna3500",
                "result": "ready",
                "findings": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pk(self) -> int:
        return int(self.sql("SELECT id FROM fall_areas")[0][0])

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def area_form(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct",
            "location": "Roof edge3500 north",
            "protection_system": "guardrail system",
            "competent_person": "Danna3500",
            "check_interval_days": "7",
            "opened_date": "2027-01-01",
            "notes": "",
            "reason": "edge spelling3500",
            "actor": "Mona3500",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_identical_corrections_refused_history_stands(self) -> None:
        board = self.get_ok("/fall-board")
        self.assertIn("Live fall-protection areas: 1", board)
        self.assertIn("check due today: 1", board)
        self.assertIn("overdue: 0", board)

        self.post_ok(f"/fall-board/{self.pk()}", self.area_form())
        note_before = self.sql("SELECT correction_note FROM fall_areas")[0][0]
        self.assertIn("Roof egde3500 north -> Roof edge3500 north", note_before)

        self.post_refused(
            f"/fall-board/{self.pk()}", self.area_form(), "already stands"
        )
        self.assertEqual(
            self.sql("SELECT correction_note FROM fall_areas"), [(note_before,)]
        )

        check_pk = self.sql("SELECT id FROM fall_area_checks")[0][0]
        self.post_refused(
            f"/fall-board/{self.pk()}",
            {
                "form": "check_correct",
                "check_pk": str(check_pk),
                "checked_date": "2027-01-04",
                "checked_by": "Danna3500",
                "result": "ready",
                "findings": "",
                "reason": "checked against sheet3500",
                "actor": "Mona3500",
                "event_date": "2027-01-11",
            },
            "already stands",
        )
        self.assertEqual(
            self.sql("SELECT correction_note FROM fall_area_checks"), [("",)]
        )
        page = self.get_ok(f"/fall-board/{self.pk()}")
        self.assertNotIn("no field changed", page)
        self.assertIn("next due: 2027-01-11", page)

        # A real spelling correction still goes through.
        self.post_ok(
            f"/fall-board/{self.pk()}",
            self.area_form(
                competent_person="Dana3500", reason="competent spelling3500"
            ),
        )
        page = self.get_ok(f"/fall-board/{self.pk()}")
        self.assertIn("Danna3500 -&gt; Dana3500", page)
        self.assertIn("next due: 2027-01-11", page)


if __name__ == "__main__":
    unittest.main()
