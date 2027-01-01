"""Scaffold inspection withdraw/restore history is kept.

Hand calculation first (today 2027-01-11): SC-12000 erected
2027-01-04, interval 7 days entered, pass inspection 2027-01-10
by Mona12000, so next due 2027-01-17 and live tags 1.
Withdrawing that inspection ("entered twice12000", Mona12000,
2027-01-11) leaves no standing inspection, so due falls back to
erected + 7 = 2027-01-11. Restoring it ("sheet confirmed12000",
Omar12000, 2027-01-11) stands it again, due 2027-01-17 once.
Both events stay named with reason, actor and date on the detail
screen and in the correction history of scaffolds.csv; a restored
inspection does not read as if it was never withdrawn. A second
withdraw ("wrong scaffold12000", Layla12000) leaves all three
events named in order.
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


class ScaffoldInspectionWithdrawHistoryWd12000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Scaffold Site12000",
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
            "/scaffolds",
            {
                "tag_id": "SC-12000",
                "site_id": "1",
                "location": "North deck12000",
                "description": "Tube and coupler12000",
                "erected_date": "2027-01-04",
                "competent_person": "Mona12000",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM scaffolds WHERE tag_id='SC-12000'")[0][0]
        )
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-10",
                "competent_person": "Mona12000",
                "result": "pass",
                "findings": "Complete12000",
            },
        )
        self.insp = int(self.sql("SELECT id FROM scaffold_inspections")[0][0])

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

    def csv_note(self) -> str:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 1)
        return rows[0]["correction_note"]

    def test_inspection_withdraw_and_restore_stay_named(self) -> None:
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-17", detail)

        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(self.insp),
                "reason": "entered twice12000",
                "actor": "Mona12000",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("entered twice12000", detail)

        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "restore_inspection",
                "inspection_id": str(self.insp),
                "reason": "sheet confirmed12000",
                "actor": "Omar12000",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-17", detail)
        self.assertIn("entered twice12000", detail)
        self.assertIn("sheet confirmed12000", detail)
        self.assertIn("Omar12000", detail)
        note = self.csv_note()
        self.assertIn("entered twice12000", note)
        self.assertIn("sheet confirmed12000", note)

        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(self.insp),
                "reason": "wrong scaffold12000",
                "actor": "Layla12000",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        for text in (
            "entered twice12000",
            "sheet confirmed12000",
            "wrong scaffold12000",
        ):
            self.assertIn(text, detail)
        self.assertLess(
            detail.index("entered twice12000"),
            detail.index("sheet confirmed12000"),
        )
        self.assertLess(
            detail.index("sheet confirmed12000"),
            detail.index("wrong scaffold12000"),
        )


if __name__ == "__main__":
    unittest.main()
