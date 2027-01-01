"""A planned inspection missed stays named on Today until finished.

Hand first, today 2027-01-11:
- Planned 2027-01-08 (Deck2421, Nadia2421), still planned:
  3 days past its planned date, named on Today.
- Planned 2027-01-11: named, not past.
- Planned 2027-01-12 and done 2027-01-08: absent.
Reopening keeps the missed one named. Finishing it clears
only it; today's planned inspection stays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class PlannedInspectionMissedWd2421Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha Yard2421", **SITE})
        self.missed = self.inspection("2027-01-08", "Deck2421", "planned")
        self.inspection("2027-01-11", "Roof2421", "planned")
        self.inspection("2027-01-12", "Future2421", "planned")
        self.inspection("2027-01-08", "Done2421", "done")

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def inspection(self, day: str, area: str, status: str) -> int:
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": day,
                "inspector": "Nadia2421",
                "area": area,
                "status": status,
                "notes": "",
            },
        )
        return int(self.sql("SELECT MAX(id) FROM inspections")[0][0])

    def test_missed_planned_inspection_named_until_finished(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Deck2421", today)
        self.assertIn("Nadia2421", today)
        self.assertIn("2027-01-08", today)
        self.assertIn("3 days past", today)
        self.assertIn("Roof2421", today)
        self.assertNotIn("Future2421", today)
        self.assertNotIn("Done2421", today)
        # Reopening the app keeps it named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Deck2421", self.get_ok("/"))
        # Finishing it clears only it.
        self.post_ok(f"/inspections/{self.missed}", {"form": "finish"})
        today = self.get_ok("/")
        self.assertNotIn("Deck2421", today)
        self.assertIn("Roof2421", today)


if __name__ == "__main__":
    unittest.main()
