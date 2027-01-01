"""Emergency drill restored outside site life (watchdog0720).

Hand calculation first (today 2027-01-11): Alpha0720 opened
2026-12-01. DR-0720 held 2027-01-09, expected 25, accounted 23,
missing 2, cadence 90 days, next due 2027-04-09. The drill is
withdrawn, then Alpha0720 closes 2027-01-08 (a withdrawn drill
does not block closure). Restoring DR-0720 is refused naming
Alpha0720 and 2027-01-08; it stays withdrawn and live drills at
Alpha0720 stay 0. Control: Beta0720 opened 2026-12-01, DR-0721
held 2027-01-07 (inside site life), expected 10, accounted 10,
missing 0, due 2027-04-07; withdrawn, Beta0720 closes
2027-01-08, restore stands: live drills at Beta0720 = 1, held.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillRestoreSiteLifeWatchdog0720Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0720", "Beta0720"):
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

    def drill(
        self,
        drill_id: str,
        site_id: str,
        drill_date: str,
        expected: str,
        accounted: str,
    ) -> dict[str, str]:
        return {
            "drill_id": drill_id,
            "site_id": site_id,
            "drill_date": drill_date,
            "kind": "fire",
            "conducted_by": "Mona0720",
            "scenario": "kitchen fire0720",
            "assembly_point": "Gate B0720",
            "evacuation_seconds": "240",
            "expected_headcount": expected,
            "accounted_headcount": accounted,
            "cadence_days": "90",
            "notes": "",
        }

    def event(self, form: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "entered twice0720",
            "actor": "Dina0720",
            "event_date": "2027-01-11",
        }

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        self.post_ok("/drills", self.drill("DR-0720", "1", "2027-01-09", "25", "23"))
        self.post_ok("/drills/1", self.event("withdraw"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0720"},
        )
        status, _h, body = self.c.post("/drills/1", self.event("restore"))
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0720", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM emergency_drills WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )

        self.post_ok("/drills", self.drill("DR-0721", "2", "2027-01-07", "10", "10"))
        self.post_ok("/drills/2", self.event("withdraw"))
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0720"},
        )
        self.post_ok("/drills/2", self.event("restore"))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM emergency_drills WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
