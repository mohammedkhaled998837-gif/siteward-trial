"""Voided equipment inspection restored beside its identical copy.

Hand calculation first (today 2027-01-11): site Alpha1050S9
opened 2026-12-01; harness H-1050S9, 30-day interval; pass
2027-01-04 by Mona1050S9 notes "webbing ok1050S9": standing 1,
due 2027-02-03. Void it: standing 0, void 1. Re-record identical:
stands, standing 1, void 1. Restore the voided original: refused
naming H-1050S9/2027-01-04/Mona1050S9 counted twice, standing
stays 1, void stays 1. Control: void the copy (standing 0, void
2), restore original stands: standing 1, void 1, due 2027-02-03.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentInspectionRestoreIdentical1050S9Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S9",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "H-1050S9",
                "kind": "harness",
                "description": "harness desc1050S9",
                "site": "Alpha1050S9",
                "basis": "days",
                "interval_days": "30",
            },
        )
        self.pk = self.sql("SELECT id FROM equipment_items WHERE item_id='H-1050S9'")[
            0
        ][0]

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

    def inspect(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2027-01-04",
                "inspector": "Mona1050S9",
                "result": "pass",
                "notes": "webbing ok1050S9",
            },
        )
        return status, str(body)

    def counts(self) -> tuple[int, int]:
        row = self.sql(
            "SELECT SUM(void_reason=''), SUM(void_reason<>'') "
            "FROM equipment_inspections WHERE item_id=?",
            (self.pk,),
        )[0]
        return int(row[0] or 0), int(row[1] or 0)

    def test_restore_beside_identical_copy_refused(self) -> None:
        status, _body = self.inspect()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 0))
        original = self.sql("SELECT id FROM equipment_inspections")[0][0]

        self.post_ok(
            f"/equipment/inspection/{original}/void",
            {"reason": "entered twice1050S9"},
        )
        self.assertEqual(self.counts(), (0, 1))

        status, _body = self.inspect()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 1))
        copy = self.sql(
            "SELECT id FROM equipment_inspections WHERE id<>?", (original,)
        )[0][0]

        _status, _h, body = self.c.post(
            f"/equipment/inspection/{original}/restore",
            {"reason": "void was wrong1050S9"},
        )
        self.assertIn("H-1050S9", body)
        self.assertIn("2027-01-04", body)
        self.assertIn("Mona1050S9", body)
        self.assertIn("twice", body)
        self.assertEqual(self.counts(), (1, 1))
        self.assertNotEqual(
            self.sql(
                "SELECT void_reason FROM equipment_inspections WHERE id=?",
                (original,),
            )[0][0],
            "",
        )

        # Control: void the copy, then the original restores.
        self.post_ok(
            f"/equipment/inspection/{copy}/void",
            {"reason": "copy entered twice1050S9"},
        )
        self.assertEqual(self.counts(), (0, 2))
        self.post_ok(
            f"/equipment/inspection/{original}/restore",
            {"reason": "void was wrong1050S9"},
        )
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(
            self.sql(
                "SELECT void_reason FROM equipment_inspections WHERE id=?",
                (original,),
            )[0][0],
            "",
        )
        status, _h, body = self.c.request("GET", "/equipment")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("2027-02-03", body)


if __name__ == "__main__":
    unittest.main()
