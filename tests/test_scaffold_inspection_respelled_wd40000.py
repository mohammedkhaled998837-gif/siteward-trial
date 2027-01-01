"""Scaffold inspection respelled is the same inspection.

Hand calculation first (today 2027-01-11):
- SC-40000 erected 2027-01-04, interval 7 days. Inspection
  2027-01-04 pass by Mona 40000, findings "Ties40000 in
  place": standing 1, next due 2027-01-11.
- Same inspection by "mona  40000", findings
  "ties40000  in place": refused naming Mona 40000, standing
  stays 1.
- Same date/findings by Omar40000: standing 2.
- Withdraw Mona 40000's inspection: standing 1. Re-record
  the respelled inspection: standing 2, withdrawn 1.
  Restoring the original is refused; standing stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldInspectionRespelledWd40000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Scaffold Site40000",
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
            "/scaffolds",
            {
                "tag_id": "SC-40000",
                "site_id": "1",
                "location": "North bay40000",
                "description": "Tube and coupler40000",
                "erected_date": "2027-01-04",
                "competent_person": "Mona 40000",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM scaffolds")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def standing(self) -> int:
        return int(
            self.sql("SELECT count(*) FROM scaffold_inspections WHERE withdrawn=0")[0][
                0
            ]
        )

    def inspect(self, person: str, findings: str) -> str:
        return self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": person,
                "result": "pass",
                "findings": findings,
            },
        )

    def test_respelled_inspection_refused_counts_stand(self) -> None:
        self.inspect("Mona 40000", "Ties40000 in place")
        self.assertEqual(self.standing(), 1)
        body = self.inspect("mona  40000", "ties40000  in place")
        self.assertIn("Mona 40000", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.standing(), 1)
        self.inspect("Omar40000", "Ties40000 in place")
        self.assertEqual(self.standing(), 2)
        original = int(
            self.sql(
                "SELECT id FROM scaffold_inspections "
                "WHERE competent_person='Mona 40000'"
            )[0][0]
        )
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(original),
                "reason": "entered twice40000",
                "actor": "Mona 40000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.standing(), 1)
        self.inspect("mona  40000", "ties40000  in place")
        self.assertEqual(self.standing(), 2)
        self.assertEqual(
            self.sql("SELECT count(*) FROM scaffold_inspections WHERE withdrawn=1")[0][
                0
            ],
            1,
        )
        body = self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "restore_inspection",
                "inspection_id": str(original),
                "reason": "sheet confirmed40000",
                "actor": "Mona 40000",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("twice", body)
        self.assertEqual(self.standing(), 2)


if __name__ == "__main__":
    unittest.main()
