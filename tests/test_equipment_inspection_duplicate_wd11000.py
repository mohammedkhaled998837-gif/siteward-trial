"""Identical live equipment inspection resubmitted refused (wd11000).

Hand calculation first (today 2027-01-11):
- Harness H-11000, 30-day interval, pass 2027-01-04 by
  Mona11000, notes "webbing ok11000": due 2027-02-03,
  cleared, live inspections 1.
- Resubmitting the identical inspection is refused naming
  H-11000; live inspections stay 1.
- A second check same day/inspector/result with different
  notes "buckle checked11000" is accepted: live 2.
- Voiding that second check, then recording it again
  identically, is accepted: live 2 again.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentInspectionDuplicateWd11000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Eq Site11000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "H-11000",
                "kind": "harness",
                "description": "harness desc11000",
                "site": "Eq Site11000",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.pk = self.sql("SELECT id FROM equipment_items WHERE item_id='H-11000'")[0][
            0
        ]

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

    def inspect(self, notes: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Mona11000",
                "result": "pass",
                "notes": notes,
            },
        )
        return status, str(body)

    def live(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM equipment_inspections "
                "WHERE item_id=? AND void_reason=''",
                (self.pk,),
            )[0][0]
        )

    def test_identical_live_inspection_refused_counts_stand(self) -> None:
        status, _body = self.inspect("webbing ok11000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 1)
        status, _h, body = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-02-03", body)
        self.assertIn("cleared", body)

        _status, body = self.inspect("webbing ok11000")
        self.assertIn("H-11000", body)
        self.assertIn("already", body)
        self.assertEqual(self.live(), 1)

        status, _body = self.inspect("buckle checked11000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)

        second = self.sql(
            "SELECT id FROM equipment_inspections WHERE notes='buckle checked11000'"
        )[0][0]
        self.post_ok(
            f"/equipment/inspection/{second}/void",
            {"reason": "entered twice11000"},
        )
        self.assertEqual(self.live(), 1)
        status, _body = self.inspect("buckle checked11000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
