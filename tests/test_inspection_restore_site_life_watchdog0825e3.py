"""Inspection restored after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha0825E3 opened
2026-12-01, done inspection dated 2027-01-09, live 1. Withdraw
it, close Alpha0825E3 2027-01-08 (a withdrawn round does not
block closure), then restore: refused naming Alpha0825E3 and
2027-01-08, live 0, withdrawn 1. Control Beta0825E3 opened
2026-12-01: done inspection dated 2027-01-07; withdraw, close
Beta0825E3 2027-01-08, restore stands (inside site life):
live 1, withdrawn 1 in total.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionRestoreSiteLifeWatchdog0825e3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0825E3", "Beta0825E3"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def counts(self) -> tuple[int, int]:
        live = self.sql("SELECT COUNT(*) FROM inspections WHERE withdrawn=0")
        gone = self.sql("SELECT COUNT(*) FROM inspections WHERE withdrawn=1")
        return int(live[0][0]), int(gone[0][0])

    def round_(self, site_id: str, day: str) -> int:
        self.post_ok(
            "/inspections",
            {
                "site_id": site_id,
                "inspection_date": day,
                "inspector": "Sara0825E3",
                "area": "Steel0825E3",
                "status": "done",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM inspections")[0][0])

    def withdraw_close(self, pk: int, site_id: int) -> None:
        self.post_ok(f"/inspections/{pk}/withdraw", {"reason": "entered twice0825e3"})
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e3"},
        )

    def test_restore_outside_site_life_refused(self) -> None:
        pk = self.round_("1", "2027-01-09")
        self.assertEqual(self.counts(), (1, 0))
        self.withdraw_close(pk, 1)
        self.assertEqual(self.counts(), (0, 1))
        status, _h, body = self.c.post(
            f"/inspections/{pk}/restore", {"reason": "round confirmed0825e3"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0825E3", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(), (0, 1))

        pk = self.round_("2", "2027-01-07")
        self.withdraw_close(pk, 2)
        status, _h, body = self.c.post(
            f"/inspections/{pk}/restore", {"reason": "round confirmed0825e3"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 1))


if __name__ == "__main__":
    unittest.main()
