"""watchdog0915k8: inspector correction into an identical inspection.

Hand calculation before running (today 2027-01-11): harness
H-0915K8, 30-day interval, pass 2027-01-04 by Mona0915K8, notes
webbing-ok0915K8: next due 2027-02-03, cleared 1, live 1. A second
pass the same day with the same result and notes by Omar0915K8 is a
different check: live 2. Correcting Omar0915K8 to Mona0915K8 (or the
respelling mona0915k8) would make the two standing inspections
identical, the state recording refuses, so it is refused naming
H-0915K8; inspector stays Omar0915K8, no correction note, live stays
2. Correcting to Petra0915K8 stands; live still 2, due stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentInspectorIdenticalWatchdog0915k8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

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

    def test_inspector_correction_into_identical_inspection_refused(self) -> None:
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0915K8",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "H-0915K8",
                "kind": "harness",
                "description": "harness desc0915k8",
                "site": "Alpha0915K8",
                "basis": "days",
                "interval_days": "30",
            },
        )
        item_pk = self.sql("SELECT id FROM equipment_items WHERE item_id='H-0915K8'")[
            0
        ][0]
        for inspector in ("Mona0915K8", "Omar0915K8"):
            self.post_ok(
                f"/equipment/{item_pk}/inspect",
                {
                    "inspection_date": "2027-01-04",
                    "inspector": inspector,
                    "result": "pass",
                    "notes": "webbing-ok0915K8",
                },
            )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_inspections WHERE void_reason=''"),
            [(2,)],
        )
        _s, _h, body = self.c.request("GET", "/equipment")
        self.assertIn("cleared: 1", body)
        self.assertIn("next due: 2027-02-03", body)
        second = self.sql(
            "SELECT id FROM equipment_inspections WHERE inspector='Omar0915K8'"
        )[0][0]
        for inspector in ("Mona0915K8", "mona0915k8"):
            status, _h, body = self.c.post(
                f"/equipment/inspection/{second}/correct-inspector",
                {"inspector": inspector, "reason": "certificate spelling0915k8"},
            )
            self.assertFalse(status.startswith("303"), (status, body[-400:]))
            self.assertIn("H-0915K8", body)
            self.assertIn("already recorded", body)
        self.assertEqual(
            self.sql(
                "SELECT inspector, correction_note FROM equipment_inspections "
                f"WHERE id={second}"
            ),
            [("Omar0915K8", "")],
        )
        self.post_ok(
            f"/equipment/inspection/{second}/correct-inspector",
            {"inspector": "Petra0915K8", "reason": "certificate spelling0915k8"},
        )
        self.assertEqual(
            self.sql(f"SELECT inspector FROM equipment_inspections WHERE id={second}"),
            [("Petra0915K8",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM equipment_inspections WHERE void_reason=''"),
            [(2,)],
        )


if __name__ == "__main__":
    unittest.main()
