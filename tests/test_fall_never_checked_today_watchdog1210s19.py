"""A never-checked fall-protection area stays named on Today.

Hand calculation first (today 2027-01-11, site opened 2026-12-01):
- FA-1210S19-A opened 2027-01-04, interval 7, no check: the fall
  board counts it never checked, waited 7 days; Today names it
  never checked, opened 2027-01-04, 7 days ago.
- FA-1210S19-B opened 2027-01-11, interval 7, no check: Today
  names it never checked, opened today.
- FA-1210S19-C opened 2027-01-04, ready check 2027-01-10,
  interval 7, due 2027-01-17: absent from Today.
- FA-1210S19-D opened 2027-01-12, not yet opened, no check:
  absent from Today.
- A ready check for A on 2027-01-11 clears A; B stays named.
  Areas 4, checks 1 -> 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallNeverCheckedTodayWatchdog1210S19Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S19",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, area_id: str, location: str, opened_date: str) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": "1",
                "location": location,
                "protection_system": "guardrail system",
                "competent_person": "Dana1210S19",
                "check_interval_days": "7",
                "opened_date": opened_date,
                "notes": "",
            },
        )

    def pk(self, area_id: str) -> int:
        return int(
            self.sql("SELECT id FROM fall_areas WHERE area_id=?", (area_id,))[0][0]
        )

    def test_never_checked_area_named_on_today_until_checked(self) -> None:
        self.add("FA-1210S19-A", "Roof edge A1210S19", "2027-01-04")
        self.add("FA-1210S19-B", "Roof edge B1210S19", "2027-01-11")
        self.add("FA-1210S19-C", "Roof edge C1210S19", "2027-01-04")
        self.add("FA-1210S19-D", "Roof edge D1210S19", "2027-01-12")
        self.post_ok(
            f"/fall-board/{self.pk('FA-1210S19-C')}/check",
            {
                "check_id": "FC-1210S19-C",
                "checked_date": "2027-01-10",
                "checked_by": "Dana1210S19",
                "result": "ready",
                "findings": "",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fall_areas"), [(4,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fall_area_checks"), [(1,)])
        self.assertIn("never checked: 2", self.get_ok("/fall-board"))

        today = self.get_ok("/")
        self.assertIn("FA-1210S19-A", today)
        self.assertIn("never checked", today)
        self.assertIn("opened 2027-01-04", today)
        self.assertIn("7 days ago", today)
        self.assertIn("FA-1210S19-B", today)
        self.assertIn("opened today", today)
        self.assertNotIn("FA-1210S19-C", today)
        self.assertNotIn("FA-1210S19-D", today)

        self.post_ok(
            f"/fall-board/{self.pk('FA-1210S19-A')}/check",
            {
                "check_id": "FC-1210S19-A",
                "checked_date": "2027-01-11",
                "checked_by": "Dana1210S19",
                "result": "ready",
                "findings": "",
            },
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fall_area_checks"), [(2,)])
        today = self.get_ok("/")
        self.assertNotIn("FA-1210S19-A", today)
        self.assertIn("FA-1210S19-B", today)


if __name__ == "__main__":
    unittest.main()
