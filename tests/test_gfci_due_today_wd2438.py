"""GFCI test due today stays named on Today.

Hand first (today 2027-01-11, interval 3 months each):
- GF-2438 pass 2026-10-11 -> due 2027-01-11: due today,
  not overdue, named on Today.
- GF2-2438 pass 2026-10-12 -> due 2027-01-12: tomorrow,
  absent from Today.
- GF3-2438 pass 2026-10-10 -> due 2027-01-10: overdue
  1 day, overdue card only.
A pass for GF-2438 on 2027-01-11 (due 2027-04-11) clears
only it; reopening the app keeps the card standing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciDueTodayWd2438Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2438",
                "opened_date": "2026-09-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, item_id: str, in_service: str) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": "1",
                "location": "Gate cabin2438",
                "description": "GFCI receptacle, temp power",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Ana2438",
                "in_service_date": in_service,
                "test_interval_months": "3",
                "notes": "",
            },
        )

    def record(self, pk: int, when: str) -> None:
        self.post_ok(
            f"/gfci/{pk}",
            {
                "form": "test",
                "tested_date": when,
                "tested_by": "Ana2438",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def today(self, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def test_due_today_named_until_tested(self) -> None:
        self.add("GF-2438", "2026-10-11")
        self.add("GF2-2438", "2026-10-12")
        self.add("GF3-2438", "2026-10-10")
        self.record(1, "2026-10-11")
        self.record(2, "2026-10-12")
        self.record(3, "2026-10-10")

        body = self.today()
        self.assertIn("GFCI tests due today", body)
        self.assertIn("GF-2438", body)
        self.assertIn("due today", body)
        self.assertNotIn("GF2-2438", body)
        self.assertIn("GFCI tests overdue or do not use", body)
        self.assertIn("GF3-2438", body)
        self.assertIn("overdue by 1 day", body)

        fresh = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("GF-2438", self.today(fresh))

        self.record(1, "2027-01-11")
        body = self.today()
        self.assertNotIn("GF-2438", body)
        self.assertIn("GF3-2438", body)


if __name__ == "__main__":
    unittest.main()
