"""Identical live inspection round resubmitted is refused.

Hand calculation first (today 2027-01-11): round 2027-01-08,
inspector Nadia14200, area "Bay 14200", status done, notes
"walked14200": live rounds 1. Identical resubmit refused naming
the standing round, live still 1. Different area is a different
round: live 2. Withdraw the first (entered twice14200): live 1.
Re-recording it identically is accepted, a withdrawn round does
not block: live 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class InspectionDuplicateWd14200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Inspection Site14200",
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

    def live(self) -> int:
        return int(self.sql("SELECT COUNT(*) FROM inspections WHERE withdrawn=0")[0][0])

    def round_fields(self, area: str = "Bay 14200") -> dict[str, str]:
        return {
            "site_id": "1",
            "inspection_date": "2027-01-08",
            "inspector": "Nadia14200",
            "area": area,
            "status": "done",
            "notes": "walked14200",
        }

    def test_identical_live_round_refused(self) -> None:
        self.post_ok("/inspections", self.round_fields())
        self.assertEqual(self.live(), 1)
        first = self.sql("SELECT id FROM inspections")[0][0]

        status, _h, body = self.c.post("/inspections", self.round_fields())
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already recorded", body)
        self.assertIn("Nadia14200", body)
        self.assertEqual(self.live(), 1)

        self.post_ok("/inspections", self.round_fields("Bay 2 14200"))
        self.assertEqual(self.live(), 2)

        self.post_ok(f"/inspections/{first}/withdraw", {"reason": "entered twice14200"})
        self.assertEqual(self.live(), 1)
        self.post_ok("/inspections", self.round_fields())
        self.assertEqual(self.live(), 2)


if __name__ == "__main__":
    unittest.main()
