"""Tool inspection overdue or failed stays named on Today.

Hand first, today 2027-01-11:
- TL-2366 angle grinder, entered interval 30, pass 2026-12-10
  guard present -> due 2027-01-09, 2 days overdue.
- TL2-2366 circular saw, entered interval 14, fail 2027-01-10
  guard missing -> do-not-use.
- TL3-2366 drill, entered interval 30, pass 2027-01-11
  -> due 2027-02-10, current, absent from the card.
Reopening the app keeps TL-2366/TL2-2366 named; recording a
passing inspection today for each clears only that tool.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolMorningWd2366Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tool Site2366",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def tool(self, **over: str) -> None:
        fields = {
            "tool_id": "TL-2366",
            "site_id": "1",
            "kind": "power",
            "name": "angle grinder2366",
            "serial": "SN-1002366",
            "location": "Tool store A2366",
            "interval_days": "30",
            "interval_basis": "site tool plan2366",
            "decided_by": "Mona2366",
            "in_service_date": "2026-12-01",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/tool-board", fields)

    def inspect(self, pk: int, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspection_id": "TI-2366-1",
            "inspected_date": "2026-12-10",
            "inspector": "Omar2366",
            "result": "pass",
            "guard_state": "present",
            "defect": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/tool-board/{pk}", fields)

    def card(self, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        start = body.find("Tool inspections overdue or do not use")
        self.assertGreaterEqual(start, 0, body[-500:])
        end = body.find("<div class='card'>", start)
        return body[start : end if end > start else len(body)]

    def test_overdue_and_failed_named_until_pass(self) -> None:
        self.tool()
        self.inspect(1)
        self.tool(
            tool_id="TL2-2366",
            name="circular saw2366",
            serial="SN-2002366",
            location="Yard store2366",
            interval_days="14",
        )
        self.inspect(
            2,
            inspection_id="TI-2366-2",
            inspected_date="2027-01-10",
            result="fail",
            guard_state="missing",
            defect="guard missing2366",
        )
        self.tool(
            tool_id="TL3-2366",
            name="drill2366",
            serial="SN-3002366",
            location="Gate compound2366",
        )
        self.inspect(3, inspection_id="TI-2366-3", inspected_date="2027-01-11")

        card = self.card()
        for text in (
            "TL-2366",
            "angle grinder2366",
            "Tool store A2366",
            "Tool Site2366",
            "2027-01-09",
            "overdue 2 days",
            "TL2-2366",
            "circular saw2366",
            "do not use",
            "2027-01-10",
            "guard missing2366",
        ):
            self.assertIn(text, card)
        self.assertNotIn("TL3-2366", card)

        # Reopening the app keeps both named.
        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        card = self.card(reopened)
        self.assertIn("TL-2366", card)
        self.assertIn("TL2-2366", card)

        # A passing inspection today clears only that tool.
        self.inspect(1, inspection_id="TI-2366-4", inspected_date="2027-01-11")
        card = self.card()
        self.assertNotIn("TL-2366", card.replace("TL2-2366", ""))
        self.assertIn("TL2-2366", card)
        self.inspect(2, inspection_id="TI-2366-5", inspected_date="2027-01-11")
        card = self.card()
        self.assertNotIn("TL2-2366", card)
        self.assertTrue(card.startswith("Tool inspections overdue or do not use</li>"))
        self.assertNotIn("None.", card)
