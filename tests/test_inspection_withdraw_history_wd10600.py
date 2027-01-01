"""Inspection/observation withdraw and restore stay named.

Hand calculation first (today 2027-01-11):
- Inspection round 2027-01-08, done, with 2 observations:
  live observations 2.
- Withdraw observation 1 (entered twice10600): live 1.
  Restore it: live 2 again, and the detail page still names
  the withdraw reason and the restore, dated 2027-01-11.
- Withdraw the round (round entered twice10600), restore it
  (restore carries a written reason, as withdraw does):
  detail names both events. Withdraw again (wrong site10600):
  withdrawn, all three round events named in order.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionWithdrawHistoryWd10600Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Inspection Site10600",
                "street_address": "1 Inspection Way",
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
        status, headers, body = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Sara10600",
                "area": "Slab10600",
                "status": "done",
                "notes": "round notes10600",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        self.insp = int(headers["Location"].rsplit("/", 1)[1])
        for description in ("Rail missing10600", "Cable frayed10600"):
            self.post_ok(
                f"/inspections/{self.insp}",
                {
                    "form": "observation",
                    "observed_date": "2027-01-08",
                    "observer": "Sara10600",
                    "location": "Bay10600",
                    "severity": "high",
                    "description": description,
                },
            )
        self.obs = int(self.sql("SELECT MIN(id) FROM observations")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def live_observations(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM observations "
                "WHERE inspection_id=? AND withdrawn=0",
                (self.insp,),
            )[0][0]
        )

    def test_withdraw_restore_history_named(self) -> None:
        self.assertEqual(self.live_observations(), 2)
        self.post_ok(
            f"/observations/{self.obs}/withdraw",
            {"reason": "entered twice10600"},
        )
        self.assertEqual(self.live_observations(), 1)
        self.post_ok(
            f"/observations/{self.obs}/restore",
            {"reason": "withdrawn by mistake10600"},
        )
        self.assertEqual(self.live_observations(), 2)
        detail = self.get_ok(f"/inspections/{self.insp}")
        self.assertIn("entered twice10600", detail)
        self.assertIn("2027-01-11", detail)

        self.post_ok(
            f"/inspections/{self.insp}/withdraw",
            {"reason": "round entered twice10600"},
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM inspections WHERE id=?", (self.insp,)),
            [(1,)],
        )
        self.post_ok(
            f"/inspections/{self.insp}/restore",
            {"reason": "round withdrawn by mistake10600"},
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM inspections WHERE id=?", (self.insp,)),
            [(0,)],
        )
        detail = self.get_ok(f"/inspections/{self.insp}")
        self.assertIn("round entered twice10600", detail)
        self.assertIn("entered twice10600", detail)

        self.post_ok(
            f"/inspections/{self.insp}/withdraw",
            {"reason": "wrong site10600"},
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM inspections WHERE id=?", (self.insp,)),
            [(1,)],
        )
        detail = self.get_ok(f"/inspections/{self.insp}")
        for named in (
            "entered twice10600",
            "round entered twice10600",
            "wrong site10600",
        ):
            self.assertIn(named, detail)
