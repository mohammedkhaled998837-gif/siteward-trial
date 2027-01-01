"""Same live tool serial respelled refused at every door (wd33000).

Hand calculation first (today 2027-01-11):
- T-33000 serial "SN 33000", interval 30, in service 2027-01-04,
  no inspection -> live 1, never inspected 1, due 2027-02-03
  (2027-01-04 + 30 days).
- Resubmitting it as T-33000B with serial "sn  33000" (lower case,
  double space) is the same tool: refused naming T-33000, counts
  stand. A different serial "SN 33001" (T-33000D) records: live 2.
- Correcting T-33000D's serial to "SN  33000" is refused naming
  T-33000; its serial stands.
- Withdrawing T-33000 frees the serial: re-recording it as
  T-33000C with "sn  33000" records once, live 2. Restoring
  T-33000 is then refused naming T-33000C, live stays 2.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolSerialRespelledWd33000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tool Site33000",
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
            "tool_id": "T-33000",
            "site_id": "1",
            "kind": "power",
            "name": "angle grinder33000",
            "serial": "SN 33000",
            "location": "Tool store33000",
            "interval_days": "30",
            "interval_basis": "site tool plan33000",
            "decided_by": "Mona33000",
            "in_service_date": "2027-01-04",
            "notes": "",
        }
        fields.update(over)
        return fields

    def board_counts(self, live: int, never: int) -> None:
        body = self.get_ok("/tool-board")
        self.assertIn(f"Live tools: {live}", body)
        self.assertIn(f"never inspected: {never}", body)

    def test_respelled_serial_is_the_same_live_tool(self) -> None:
        self.post_ok("/tool-board", self.tool_fields())
        body = self.get_ok("/tool-board")
        self.assertIn("Live tools: 1", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("2027-02-03", body)

        # Same serial, lower case and a double space: same tool.
        status, _h, body = self.c.post(
            "/tool-board",
            self.tool_fields(tool_id="T-33000B", serial="sn  33000"),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already recorded on live tool T-33000", body)
        self.assertIn("nothing was stored", body)
        self.board_counts(1, 1)

        # A genuinely different serial records.
        self.post_ok(
            "/tool-board",
            self.tool_fields(tool_id="T-33000D", serial="SN 33001"),
        )
        self.board_counts(2, 2)

        # Correcting the second tool onto the first serial is refused.
        fields = self.tool_fields(serial="SN  33000")
        fields.pop("tool_id")
        fields.pop("site_id")
        fields.update(
            {
                "form": "correct",
                "reason": "serial read again33000",
                "actor": "Mona33000",
                "event_date": "2027-01-11",
            }
        )
        status, _h, body = self.c.post("/tool-board/2", fields)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already recorded on live tool T-33000", body)
        detail = self.get_ok("/tool-board/2")
        self.assertIn("serial: SN 33001", detail)
        self.board_counts(2, 2)

        # Withdrawn does not block re-recording the same tool.
        self.post_ok(
            "/tool-board/1",
            {
                "form": "withdraw",
                "reason": "entered twice33000",
                "actor": "Mona33000",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/tool-board",
            self.tool_fields(tool_id="T-33000C", serial="sn  33000"),
        )
        self.board_counts(2, 2)

        # Restoring the withdrawn copy cannot recreate the duplicate.
        status, _h, body = self.c.post(
            "/tool-board/1",
            {
                "form": "restore",
                "reason": "sheet confirmed33000",
                "actor": "Omar33000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("already recorded on live tool T-33000C", body)
        self.board_counts(2, 2)

        rows = list(csv.reader(io.StringIO(self.get_ok("/tool-board.csv"))))
        self.assertEqual(
            [row[0] for row in rows[1:]],
            ["T-33000", "T-33000D", "T-33000C"],
        )


if __name__ == "__main__":
    unittest.main()
