"""Voided ladder inspection restored beside its identical copy.

Hand calculation first (today 2027-01-11): Alpha1050S11 opened
2026-12-01, ladder LD-1050S11 interval 30 days, pass inspection
2027-01-04 by Mona1050S11 notes "rungs ok1050S11": standing 1,
void 0, due 2027-02-03 (2027-01-04 + 30 days). Voided via the
ladder door: standing 0, void 1. Identical inspection re-recorded
via the ladder door stands: standing 1, void 1. Restoring the
voided original via the ladder door is refused naming LD-1050S11,
2027-01-04 and Mona1050S11; standing stays 1, void stays 1.
Control: void the copy (standing 0, void 2), restore the original
stands: standing 1, void 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderInspectionRestoreIdenticalWatchdog1050S11Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S11",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/ladders",
            {
                "item_id": "LD-1050S11",
                "description": "Extension ladder1050s11",
                "site": "Alpha1050S11",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.item_pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='LD-1050S11'")[0][0]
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

    def inspect(self) -> None:
        self.post_ok(
            f"/ladders/{self.item_pk}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Mona1050S11",
                "result": "pass",
                "notes": "rungs ok1050S11",
            },
        )

    def counts(self) -> tuple[int, int]:
        rows = self.sql(
            "SELECT SUM(void_reason=''), SUM(void_reason<>'') "
            f"FROM equipment_inspections WHERE item_id={self.item_pk}"
        )
        return int(rows[0][0]), int(rows[0][1])

    def test_restore_beside_identical_copy_refused_control_stands(self) -> None:
        self.inspect()
        original = int(
            self.sql(
                f"SELECT id FROM equipment_inspections WHERE item_id={self.item_pk}"
            )[0][0]
        )
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok(
            f"/ladders/inspection/{original}/void",
            {"reason": "entered twice1050s11"},
        )
        self.assertEqual(self.counts(), (0, 1))
        self.inspect()
        self.assertEqual(self.counts(), (1, 1))
        copy = int(
            self.sql(
                "SELECT id FROM equipment_inspections "
                f"WHERE item_id={self.item_pk} AND void_reason=''"
            )[0][0]
        )
        status, _h, body = self.c.post(
            f"/ladders/inspection/{original}/restore",
            {"reason": "record confirmed1050s11"},
        )
        self.assertIn("LD-1050S11", str(body), (status, str(body)[-400:]))
        self.assertIn("2027-01-04", str(body))
        self.assertIn("Mona1050S11", str(body))
        self.assertIn("counted twice", str(body))
        self.assertEqual(self.counts(), (1, 1), (status, str(body)[-400:]))

        self.post_ok(
            f"/ladders/inspection/{copy}/void",
            {"reason": "copy entered twice1050s11"},
        )
        self.assertEqual(self.counts(), (0, 2))
        self.post_ok(
            f"/ladders/inspection/{original}/restore",
            {"reason": "record confirmed1050s11"},
        )
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM equipment_inspections "
                f"WHERE id={original} AND void_reason=''"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
