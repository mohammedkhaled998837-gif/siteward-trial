"""Excavation inspection restored outside site life (watchdog0833f1).

Hand calculation first (today 2027-01-11): Alpha0833F1 opened
2026-12-01, excavation EX-A0833F1 at North trench0833f1, depth
6.5 ft, shoring / hydraulic shores, opened 2027-01-05, daily
inspection 2027-01-09 by Mona0833F1 safe_to_enter; live
inspections = 1. Withdrawn (entered twice0833f1, Dana0833F1,
2027-01-10), then Alpha0833F1 closes 2027-01-08 (a withdrawn
inspection does not block closure); live = 0. Restoring it is
refused naming Alpha0833F1 and 2027-01-08; it stays withdrawn,
live stays 0. Control: Beta0833F1 opened 2026-12-01,
EX-B0833F1 same trench/depth/system opened 2027-01-05,
inspection 2027-01-07; withdrawn, Beta0833F1 closes
2027-01-08, restore stands (inside site life): live
inspections at Beta0833F1 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationInspectionRestoreSiteLifeWatchdog0833f1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0833F1", "Beta0833F1"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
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

    def excavation_with_inspection(
        self, excavation_id: str, site_id: str, inspected: str
    ) -> tuple[int, int]:
        self.post_ok(
            "/excavations",
            {
                "excavation_id": excavation_id,
                "site_id": site_id,
                "location": "North trench0833f1",
                "depth_feet": "6.5",
                "protective_system": "shoring",
                "system_detail": "hydraulic shores",
                "opened_date": "2027-01-05",
                "notes": "",
            },
        )
        pk = int(
            self.sql(
                "SELECT id FROM excavations WHERE excavation_id='" + excavation_id + "'"
            )[0][0]
        )
        self.post_ok(
            f"/excavations/{pk}",
            {
                "form": "inspect",
                "inspected_date": inspected,
                "competent_person": "Mona0833F1",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        inspection_pk = int(
            self.sql(
                "SELECT id FROM excavation_inspections WHERE excavation_pk=" + str(pk)
            )[0][0]
        )
        return pk, inspection_pk

    def live_inspections(self, site_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM excavation_inspections i "
            "JOIN excavations e ON e.id=i.excavation_pk "
            f"WHERE e.site_id={site_id} AND i.withdrawn=0"
        )

    def withdraw_inspection(self, pk: int, inspection_pk: int) -> None:
        self.post_ok(
            f"/excavations/{pk}",
            {
                "form": "withdraw_inspection",
                "inspection_id": str(inspection_pk),
                "reason": "entered twice0833f1",
                "actor": "Dana0833F1",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0833f1"},
        )

    def restore_inspection(self, pk: int, inspection_pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/excavations/{pk}",
            {
                "form": "restore_inspection",
                "inspection_id": str(inspection_pk),
                "reason": "record confirmed0833f1",
                "actor": "Dana0833F1",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk, inspection_pk = self.excavation_with_inspection(
            "EX-A0833F1", "1", "2027-01-09"
        )
        self.assertEqual(self.live_inspections(1), [(1,)])
        self.withdraw_inspection(pk, inspection_pk)
        self.assertEqual(self.live_inspections(1), [(0,)])
        self.close(1)
        status, body = self.restore_inspection(pk, inspection_pk)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0833F1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live_inspections(1), [(0,)])

        pk, inspection_pk = self.excavation_with_inspection(
            "EX-B0833F1", "2", "2027-01-07"
        )
        self.withdraw_inspection(pk, inspection_pk)
        self.close(2)
        status, body = self.restore_inspection(pk, inspection_pk)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(self.live_inspections(2), [(1,)])


if __name__ == "__main__":
    unittest.main()
