"""Respelled tool and inspection IDs refused naming the standing ID (wd55000).

Hand calculation first (today 2027-01-11):
- "TL 55000" serial SN55000, interval 30, in service 2027-01-04,
  no inspection -> live 1, never inspected 1, due 2027-02-03.
- A different tool (serial SN55001) as "tl  55000" is the same ID
  respelled: refused naming "TL 55000", live stays 1.
- The same tool under "TL 55001" stands: live 2.
- Inspection "IN 55000" pass on TL 55000 records once; "in  55000"
  on TL 55001 is refused naming "IN 55000"; "IN 55001" stands.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolIdRespelledWd55000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tool Site55000",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def tool_fields(self, **over: str) -> dict[str, str]:
        fields = {
            "tool_id": "TL 55000",
            "site_id": "1",
            "kind": "power",
            "name": "angle grinder55000",
            "serial": "SN55000",
            "location": "Tool store55000",
            "interval_days": "30",
            "interval_basis": "site tool plan55000",
            "decided_by": "Mona55000",
            "in_service_date": "2027-01-04",
            "notes": "",
        }
        fields.update(over)
        return fields

    def inspect_fields(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "inspect",
            "inspection_id": "IN 55000",
            "inspected_date": "2027-01-11",
            "inspector": "Mona55000",
            "result": "pass",
            "guard_state": "present",
            "defect": "",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_respelled_tool_and_inspection_ids_refused(self) -> None:
        self.post_ok("/tool-board", self.tool_fields())
        body = self.get_ok("/tool-board")
        self.assertIn("Live tools: 1", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("2027-02-03", body)

        # Same tool ID, lower case and a double space, different
        # tool content: only the ID door can refuse it.
        status, _h, body = self.c.post(
            "/tool-board",
            self.tool_fields(
                tool_id="tl  55000", name="hammer drill55000", serial="SN55001"
            ),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("TL 55000", body)
        self.assertIn("already recorded", body)
        self.assertIn("nothing was stored", body)
        self.assertIn("Live tools: 1", self.get_ok("/tool-board"))

        # A genuinely different ID stands.
        self.post_ok(
            "/tool-board",
            self.tool_fields(
                tool_id="TL 55001", name="hammer drill55000", serial="SN55001"
            ),
        )
        self.assertIn("Live tools: 2", self.get_ok("/tool-board"))

        # Inspection ID door: same shape.
        self.post_ok("/tool-board/1", self.inspect_fields())
        status, _h, body = self.c.post(
            "/tool-board/2", self.inspect_fields(inspection_id="in  55000")
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("IN 55000", body)
        self.assertIn("already recorded", body)
        self.post_ok("/tool-board/2", self.inspect_fields(inspection_id="IN 55001"))
        csv_body = self.get_ok("/tool-board.csv")
        self.assertIn("TL 55000", csv_body)
        self.assertIn("TL 55001", csv_body)
        self.assertNotIn("tl  55000", csv_body)


if __name__ == "__main__":
    unittest.main()
