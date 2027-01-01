"""Safety walk restored outside site life (watchdog0757b5).

Hand calculation first (today 2027-01-11): Alpha0757 opened
2026-12-01, walk SW-A0757 on 2027-01-09 by Mona0757, area
Levels0757. The walk is withdrawn, then Alpha0757 closes
2027-01-08 (a withdrawn walk does not block closure). Restoring
it is refused naming Alpha0757 and 2027-01-08; it stays
withdrawn and live walks at Alpha0757 stay 0. Control: Beta0757
opened 2026-12-01, walk SW-B0757 on 2027-01-07 by Omar0757;
withdrawn, Beta0757 closes 2027-01-08, restore stands (inside
site life): live walks at Beta0757 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class WalkRestoreSiteLifeWatchdog0757b5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0757", "Beta0757"):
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

    def walk(self, walk_id: str, site_id: str, walk_date: str, walked_by: str) -> int:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": walk_id,
                "site_id": site_id,
                "walk_date": walk_date,
                "walked_by": walked_by,
                "area": "Levels0757",
                "notes": "weekly0757",
            },
        )
        return int(
            self.sql("SELECT id FROM safety_walks WHERE walk_id='" + walk_id + "'")[0][
                0
            ]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/safety-walk/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0757",
                "actor": "Dana0757",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0757"},
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.walk("SW-A0757", "1", "2027-01-09", "Mona0757")
        self.withdraw(pk)
        self.close(1)
        status, _h, body = self.c.post(
            f"/safety-walk/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0757",
                "actor": "Dana0757",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0757", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM safety_walks WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )

        pk = self.walk("SW-B0757", "2", "2027-01-07", "Omar0757")
        self.withdraw(pk)
        self.close(2)
        self.post_ok(
            f"/safety-walk/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0757",
                "actor": "Dana0757",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM safety_walks WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
