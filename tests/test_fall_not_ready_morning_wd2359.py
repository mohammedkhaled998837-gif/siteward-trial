"""Fall area failed inspection named on Today until it passes.

Hand calculation first (today 2027-01-11):
- FA-2359 opened 2027-01-05, interval 7, ready 2027-01-08,
  then not ready 2027-01-10 "guardrail missing at edge":
  latest standing check is the failure, 1 day ago, so the
  area is not ready and must be named on Today with its
  location, site, failure date and findings until a passing
  check is recorded. Reopening the app keeps it there.
- FA2-2359 opened 2027-01-05, ready 2027-01-11: ready, next
  due 2027-01-18, so it is not in the card.
Recording a ready check for FA-2359 on 2027-01-11 clears
only it (next due 2027-01-18 on the board).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallNotReadyMorningWd2359Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def pk(self, area_id: str) -> int:
        conn = sqlite3.connect(self.db)
        rows: list[tuple[Any, ...]] = conn.execute(
            "SELECT id FROM fall_areas WHERE area_id=?", (area_id,)
        ).fetchall()
        conn.close()
        return int(rows[0][0])

    def add(self, area_id: str, location: str) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": "1",
                "location": location,
                "protection_system": "guardrail system",
                "competent_person": "Dana",
                "check_interval_days": "7",
                "opened_date": "2027-01-05",
                "notes": "",
            },
        )

    def check(
        self, area_id: str, check_id: str, when: str, result: str, findings: str = ""
    ) -> None:
        self.post_ok(
            f"/fall-board/{self.pk(area_id)}/check",
            {
                "check_id": check_id,
                "checked_date": when,
                "checked_by": "Dana",
                "result": result,
                "findings": findings,
            },
        )

    def test_failed_area_named_on_today_until_passing(self) -> None:
        self.add("FA-2359", "Roof edge north")
        self.check("FA-2359", "FC-2359A", "2027-01-08", "ready")
        self.check(
            "FA-2359",
            "FC-2359B",
            "2027-01-10",
            "not_ready",
            "guardrail missing at edge",
        )
        self.add("FA2-2359", "Roof edge south")
        self.check("FA2-2359", "FC-2359C", "2027-01-11", "ready")

        board = self.get_ok("/fall-board")
        self.assertIn("not ready", board)
        self.assertIn("guardrail missing at edge", board)

        today = self.get_ok("/")
        self.assertIn("Fall-protection areas not ready", today)
        self.assertIn("FA-2359", today)
        self.assertIn("Roof edge north", today)
        self.assertIn("Alpha Yard", today)
        self.assertIn("2027-01-10", today)
        self.assertIn("guardrail missing at edge", today)
        self.assertNotIn("FA2-2359", today)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("FA-2359", self.get_ok("/", reopened))

        self.check("FA-2359", "FC-2359D", "2027-01-11", "ready")
        today = self.get_ok("/")
        self.assertNotIn("FA-2359", today)
        self.assertIn("2027-01-18", self.get_ok("/fall-board"))


if __name__ == "__main__":
    unittest.main()
