"""Assured-grounding kinds come due separately.

Hand first (today 2027-04-02, site opened 2026-12-01):
- AG-1210S23 assured, interval 3 months, in service
  2027-01-01; continuity pass 2027-01-01 -> due 2027-04-01;
  correct-attachment pass 2027-03-01 -> due 2027-06-01.
  Item due is the earliest, 2027-04-01: overdue by 1 day.
- AG-1210S23B assured, interval 3, in service 2027-01-01;
  continuity 2027-02-01 -> 2027-05-01, attachment
  2027-02-15 -> 2027-05-15: due 2027-05-01, not overdue.
- AG-1210S23C assured, interval 3, in service 2027-01-01,
  continuity only 2027-03-01: attachment never recorded, due
  from in-service 2027-04-01, overdue by 1 day. Recording
  the attachment pass 2027-04-02 leaves continuity due
  2027-06-01 and clears the overdue.
- GF-1210S23 gfci, interval 1, in service 2027-03-01, trip
  pass 2027-03-05: due 2027-04-05, unchanged.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciKindDueWatchdog1210s23Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 2)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S23",
                "opened_date": "2026-12-01",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def add(self, item_id: str, kind: str, in_service: str, months: str) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": "1",
                "location": f"Bay {item_id}",
                "description": "cord set",
                "protection_kind": kind,
                "fixed_not_exposed": "no",
                "competent_person": "Ana1210S23",
                "in_service_date": in_service,
                "test_interval_months": months,
                "notes": "",
            },
        )

    def record(self, pk: int, when: str, kind: str) -> None:
        self.post_ok(
            f"/gfci/{pk}",
            {
                "form": "test",
                "tested_date": when,
                "tested_by": "Ana1210S23",
                "test_kind": kind,
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def test_each_required_kind_keeps_its_own_due_date(self) -> None:
        self.add("AG-1210S23", "assured_grounding", "2027-01-01", "3")
        self.record(1, "2027-01-01", "continuity")
        self.record(1, "2027-03-01", "correct_attachment")
        self.add("AG-1210S23B", "assured_grounding", "2027-01-01", "3")
        self.record(2, "2027-02-01", "continuity")
        self.record(2, "2027-02-15", "correct_attachment")
        self.add("AG-1210S23C", "assured_grounding", "2027-01-01", "3")
        self.record(3, "2027-03-01", "continuity")
        self.add("GF-1210S23", "gfci", "2027-03-01", "1")
        self.record(4, "2027-03-05", "gfci_trip")

        body = self.get_ok("/gfci")
        self.assertIn("overdue tests: 2", body)
        detail = self.get_ok("/gfci/1")
        self.assertIn("next test due 2027-04-01", detail)
        self.assertIn("overdue by 1 day", detail)
        self.assertIn("next test due 2027-05-01", self.get_ok("/gfci/2"))
        self.assertIn("next test due 2027-04-01", self.get_ok("/gfci/3"))
        self.assertIn("next test due 2027-04-05", self.get_ok("/gfci/4"))

        today = self.get_ok("/")
        self.assertIn("AG-1210S23", today)
        self.assertIn("AG-1210S23C", today)
        self.assertNotIn("AG-1210S23B", today)
        self.assertNotIn("GF-1210S23", today)

        self.record(3, "2027-04-02", "correct_attachment")
        self.assertIn("next test due 2027-06-01", self.get_ok("/gfci/3"))
        self.assertIn("overdue tests: 1", self.get_ok("/gfci"))


if __name__ == "__main__":
    unittest.main()
