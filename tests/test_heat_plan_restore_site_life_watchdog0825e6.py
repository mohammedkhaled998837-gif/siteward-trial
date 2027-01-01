"""Heat-plan check restored after its site closed (watchdog0825e6).

Hand calculation first (today 2027-01-11): Alpha0825E6 opened
2026-12-01. HP-A0825E6 day shift, Dina0825E6, all four elements
ready, check_date 2027-01-09: live 1, all-ready 1, gaps 0.
Withdraw it, then close Alpha0825E6 on 2027-01-08 (a withdrawn
check does not block closure): live 0. Restoring HP-A0825E6 is
refused naming Alpha0825E6 and 2027-01-08, because 2027-01-09
is after closure; it stays withdrawn, live 0, all-ready 0.
Control: Beta0825E6 opened 2026-12-01, HP-B0825E6 same values
dated 2027-01-07 (inside site life); withdrawn, Beta0825E6
closes 2027-01-08, restore stands: live 1, all-ready 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatPlanRestoreSiteLifeWatchdog0825e6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0825E6", "Beta0825E6"):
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

    def check(self, check_id: str, site_id: str, check_date: str) -> dict[str, str]:
        return {
            "check_id": check_id,
            "site_id": site_id,
            "check_date": check_date,
            "shift": "day",
            "checked_by": "Dina0825E6",
            "water_status": "ready",
            "shade_status": "ready",
            "rest_status": "ready",
            "emergency_status": "ready",
            "corrective_action": "",
            "notes": "",
        }

    def event(self, form: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "entered twice0825e6",
            "actor": "Dana0825E6",
            "event_date": "2027-01-10",
        }

    def live(self, site_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM heat_plan_checks "
            f"WHERE site_id={site_id} AND withdrawn=0"
        )

    def test_restore_after_site_closed_refused_inside_stands(self) -> None:
        self.post_ok("/heat-plan", self.check("HP-A0825E6", "1", "2027-01-09"))
        self.assertEqual(self.live(1), [(1,)])
        self.post_ok("/heat-plan/1", self.event("withdraw"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e6"},
        )
        self.assertEqual(self.live(1), [(0,)])
        status, _h, body = self.c.post("/heat-plan/1", self.event("restore"))
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0825E6", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live(1), [(0,)])

        self.post_ok("/heat-plan", self.check("HP-B0825E6", "2", "2027-01-07"))
        self.post_ok("/heat-plan/2", self.event("withdraw"))
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e6"},
        )
        self.post_ok("/heat-plan/2", self.event("restore"))
        self.assertEqual(self.live(2), [(1,)])


if __name__ == "__main__":
    unittest.main()
