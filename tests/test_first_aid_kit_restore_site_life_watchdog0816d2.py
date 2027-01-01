"""First-aid kit restored outside site life (watchdog0816d2).

Hand calculation first (today 2027-01-11): Alpha0816D2 opened
2026-12-01, kit FA-A0816D2 at Gate cabin0816d2, bandages0816d2,
Mona0816D2, placed 2027-01-09, interval 7 days, next due
2027-01-16; live kits at Alpha0816D2 = 1. Withdrawn (entered
twice0816d2, Dana0816D2, 2027-01-10), then Alpha0816D2 closes
2027-01-08; live = 0. Restoring it is refused naming Alpha0816D2
and 2027-01-08; it stays withdrawn, live stays 0. Control:
Beta0816D2 opened 2026-12-01, FA-B0816D2 placed 2027-01-07,
next due 2027-01-14; withdrawn, Beta0816D2 closes 2027-01-08,
restore stands (inside site life): live kits at Beta0816D2 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidKitRestoreSiteLifeWatchdog0816d2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0816D2", "Beta0816D2"):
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

    def kit(self, kit_id: str, site_id: str, placed: str) -> int:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": site_id,
                "location": "Gate cabin0816d2",
                "contents": "bandages0816d2",
                "responsible": "Mona0816D2",
                "placed_date": placed,
                "check_interval_days": "7",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='" + kit_id + "'")[0][
                0
            ]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/first-aid/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0816d2",
                "actor": "Dana0816D2",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0816d2"},
        )

    def live(self, site_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM first_aid_kits "
            f"WHERE site_id={site_id} AND withdrawn=0"
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.kit("FA-A0816D2", "1", "2027-01-09")
        self.assertEqual(self.live(1), [(1,)])
        self.withdraw(pk)
        self.close(1)
        status, _h, body = self.c.post(
            f"/first-aid/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816d2",
                "actor": "Dana0816D2",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0816D2", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(1), [(0,)])

        pk = self.kit("FA-B0816D2", "2", "2027-01-07")
        self.withdraw(pk)
        self.close(2)
        self.post_ok(
            f"/first-aid/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816d2",
                "actor": "Dana0816D2",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(2), [(1,)])


if __name__ == "__main__":
    unittest.main()
