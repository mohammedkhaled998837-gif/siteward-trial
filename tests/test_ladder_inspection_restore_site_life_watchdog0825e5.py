"""Ladder inspection restored outside site life (watchdog0825e5).

Hand calculation first (today 2027-01-11): Alpha0825E5 opened
2026-12-01, ladder LD-A0825E5 inspected 2027-01-09 pass;
live inspections = 1. Voided, then Alpha0825E5 closes
2027-01-08; live = 0. Restoring through the ladder door is
refused naming Alpha0825E5 and 2027-01-08; it stays void, live
stays 0. Control: Beta0825E5 opened 2026-12-01, LD-B0825E5
inspected 2027-01-07; voided, Beta0825E5 closes 2027-01-08,
restore stands (inside site life): live inspections = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LadderInspectionRestoreSiteLifeWatchdog0825e5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0825E5", "Beta0825E5"):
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

    def ladder_inspection(self, item_id: str, site: str, day: str) -> int:
        self.post_ok(
            "/ladders",
            {
                "item_id": item_id,
                "description": "Extension ladder0825e5",
                "site": site,
                "basis": "days",
                "interval_days": "30",
            },
        )
        pk = int(
            self.sql("SELECT id FROM equipment_items WHERE item_id='" + item_id + "'")[
                0
            ][0]
        )
        self.post_ok(
            f"/ladders/{pk}/inspect",
            {
                "inspection_date": day,
                "inspector": "Mona0825E5",
                "result": "pass",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM equipment_inspections WHERE item_id=" + str(pk))[
                0
            ][0]
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e5"},
        )

    def live(self, inspection_pk: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM equipment_inspections "
            f"WHERE id={inspection_pk} AND void_reason=''"
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.ladder_inspection("LD-A0825E5", "Alpha0825E5", "2027-01-09")
        self.assertEqual(self.live(pk), [(1,)])
        self.post_ok(
            f"/ladders/inspection/{pk}/void", {"reason": "entered twice0825e5"}
        )
        self.assertEqual(self.live(pk), [(0,)])
        self.close(1)
        status, _h, body = self.c.post(
            f"/ladders/inspection/{pk}/restore",
            {"reason": "record confirmed0825e5"},
        )
        self.assertIn("Alpha0825E5", str(body))
        self.assertIn("2027-01-08", str(body))
        self.assertEqual(self.live(pk), [(0,)], (status, str(body)[-400:]))

        pk = self.ladder_inspection("LD-B0825E5", "Beta0825E5", "2027-01-07")
        self.post_ok(
            f"/ladders/inspection/{pk}/void", {"reason": "entered twice0825e5"}
        )
        self.close(2)
        status, _h, body = self.c.post(
            f"/ladders/inspection/{pk}/restore",
            {"reason": "record confirmed0825e5"},
        )
        self.assertTrue(status.startswith(("200", "303")), (status, str(body)[-400:]))
        self.assertEqual(self.live(pk), [(1,)])


if __name__ == "__main__":
    unittest.main()
