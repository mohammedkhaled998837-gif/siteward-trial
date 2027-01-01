"""Tool inspection due today named on Today until inspected.

Hand first, today 2027-01-11, entered interval 30 days:
- TL-2443 pass 2026-12-12 -> due 2027-01-11, due today,
  not overdue; named on Today.
- TL2-2443 pass 2026-12-13 -> due 2027-01-12, absent.
- TL3-2443 pass 2026-12-11 -> due 2027-01-10, overdue
  1 day, in the overdue card only.
Reopening keeps TL-2443 named; a pass today clears only it.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolDueTodayWd2443Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tool Site2443",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def tool(self, tool_id: str, name: str) -> None:
        self.post_ok(
            "/tool-board",
            {
                "tool_id": tool_id,
                "site_id": "1",
                "kind": "power",
                "name": name,
                "serial": f"SN-{tool_id}",
                "location": "Tool store2443",
                "interval_days": "30",
                "interval_basis": "site tool plan2443",
                "decided_by": "Mona2443",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )

    def inspect(self, pk: int, inspection_id: str, when: str) -> None:
        self.post_ok(
            f"/tool-board/{pk}",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": when,
                "inspector": "Omar2443",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_tool_due_today_named_until_pass(self) -> None:
        self.tool("TL-2443", "angle grinder2443")
        self.inspect(1, "TI-2443-1", "2026-12-12")
        self.tool("TL2-2443", "circular saw2443")
        self.inspect(2, "TI-2443-2", "2026-12-13")
        self.tool("TL3-2443", "drill2443")
        self.inspect(3, "TI-2443-3", "2026-12-11")

        body = self.today()
        self.assertIn("Tool inspections due today", body)
        self.assertIn("TL-2443", body)
        self.assertIn("2027-01-11", body)
        self.assertNotIn("TL2-2443", body)
        self.assertIn("TL3-2443", body)
        self.assertIn("overdue 1 days", body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("TL-2443", self.today())

        self.inspect(1, "TI-2443-4", "2027-01-11")
        body = self.today()
        self.assertNotIn("TL-2443", body.replace("TL3-2443", ""))
        self.assertIn("TL3-2443", body)


if __name__ == "__main__":
    unittest.main()
