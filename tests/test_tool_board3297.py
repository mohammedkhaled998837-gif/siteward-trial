"""Tool inspection board: hand/power tools due board.

Hand calculation first (today 2027-03-10):
- TB-1 angle grinder interval 30, pass 2027-02-20 guard present
  -> due 2027-03-22 current.
- TB-2 circular saw interval 14, pass 2027-02-24 ->
  due 2027-03-10 due today.
- TB-3 hammer drill interval 30, pass 2027-01-20 ->
  due 2027-02-19 overdue 19 days.
- TB-4 bench grinder interval 7, fail 2027-03-09 guard missing
  -> failed do-not-use.
- TB-5 wrench set interval 30 in-service 2027-02-25, no inspection
  -> never inspected, due 2027-03-27.
Live 5, current 1, due today 1, overdue 1, failed 1, never 1,
current share 20.00%. Pass TB-4 2027-03-10 -> due 2027-03-17:
current 2, failed 0, 40.00%. Correct TB-3 interval 30->60:
due 2027-03-21 current 3, overdue 0, 60.00%. Withdraw TB-5:
live 4, never 0, 75.00%. Restore: live 5, never 1, 60.00%.
Export header + 5 rows, formula escaped.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolBoard3297Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/sites",
            {
                "name": "Tool Site3297",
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

    def tool(self, **over: str) -> None:
        fields = {
            "tool_id": "TB-1",
            "site_id": "1",
            "kind": "power",
            "name": "angle grinder3297",
            "serial": "SN-1003297",
            "location": "Tool store A3297",
            "interval_days": "30",
            "interval_basis": "site tool plan3297",
            "decided_by": "Mona3297",
            "in_service_date": "2027-01-01",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/tool-board", fields)

    def inspect(self, pk: int, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspection_id": "TI-1",
            "inspected_date": "2027-02-20",
            "inspector": "Omar3297",
            "result": "pass",
            "guard_state": "present",
            "defect": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/tool-board/{pk}", fields)

    def counts(self) -> tuple[int, int]:
        return (
            self.sql("SELECT COUNT(*) FROM tools")[0][0],
            self.sql("SELECT COUNT(*) FROM tool_inspections")[0][0],
        )

    def test_board_hand_calc(self) -> None:
        body = self.get_ok("/tool-board")
        self.assertIn("Live tools: 0", body)
        self.assertIn("current share: undefined", body)
        self.tool()
        self.inspect(1)
        self.tool(
            tool_id="TB-2",
            name="circular saw3297",
            serial="SN-2003297",
            location="=Yard store3297",
            interval_days="14",
            in_service_date="2027-02-01",
        )
        self.inspect(2, inspection_id="TI-2", inspected_date="2027-02-24")
        self.tool(
            tool_id="TB-3",
            name="hammer drill3297",
            serial="SN-3003297",
            location="Gate compound3297",
            in_service_date="2027-01-15",
        )
        self.inspect(3, inspection_id="TI-3", inspected_date="2027-01-20")
        self.tool(
            tool_id="TB-4",
            kind="abrasive",
            name="bench grinder3297",
            serial="SN-4003297",
            location="Workshop3297",
            interval_days="7",
            in_service_date="2027-03-01",
        )
        self.inspect(
            4,
            inspection_id="TI-4",
            inspected_date="2027-03-09",
            result="fail",
            guard_state="missing",
            defect="guard missing3297",
        )
        self.tool(
            tool_id="TB-5",
            kind="hand",
            name="wrench set3297",
            serial="SN-5003297",
            location="Tool store B3297",
            in_service_date="2027-02-25",
        )
        body = self.get_ok("/tool-board")
        for text in (
            "Live tools: 5",
            "current: 1",
            "due today: 1",
            "overdue: 1",
            "failed do-not-use: 1",
            "never inspected: 1",
            "current share: 20.00%",
            "2027-03-22",
            "2027-03-10",
            "2027-02-19",
            "overdue 19 days",
            "2027-03-27",
        ):
            self.assertIn(text, body)
        # A later pass with the guard back clears the failed tool.
        self.inspect(4, inspection_id="TI-5", inspected_date="2027-03-10")
        body = self.get_ok("/tool-board")
        self.assertIn("current: 2", body)
        self.assertIn("failed do-not-use: 0", body)
        self.assertIn("current share: 40.00%", body)
        self.assertIn("2027-03-17", body)
        # Correcting the entered interval moves the due date.
        self.post_ok(
            "/tool-board/3",
            {
                "form": "correct",
                "kind": "power",
                "name": "hammer drill3297",
                "serial": "SN-3003297",
                "location": "Gate compound3297",
                "interval_days": "60",
                "interval_basis": "site tool plan3297 rev2",
                "decided_by": "Mona3297",
                "in_service_date": "2027-01-15",
                "notes": "",
                "reason": "plan revised3297",
                "actor": "Mona3297",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/tool-board")
        self.assertIn("current: 3", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("current share: 60.00%", body)
        self.assertIn("2027-03-21", body)
        detail = self.get_ok("/tool-board/3")
        self.assertIn("interval_days 30 -&gt; 60", detail)
        # Withdraw and restore the never-inspected wrench set.
        self.post_ok(
            "/tool-board/5",
            {
                "form": "withdraw",
                "reason": "sent for repair3297",
                "actor": "Mona3297",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/tool-board")
        self.assertIn("Live tools: 4", body)
        self.assertIn("never inspected: 0", body)
        self.assertIn("current share: 75.00%", body)
        self.post_ok(
            "/tool-board/5",
            {
                "form": "restore",
                "reason": "back on site3297",
                "actor": "Mona3297",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/tool-board")
        self.assertIn("Live tools: 5", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("current share: 60.00%", body)
        # Export: header + 5 rows, formula cell escaped.
        status, _h, body = self.c.request("GET", "/tool-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 6)
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Yard store3297", flat)

    def test_refusals_save_nothing(self) -> None:
        self.tool()
        self.inspect(1)
        before = self.counts()
        bad_tools = [
            {"tool_id": "tb-1", "serial": "SN-9003297"},
            {"tool_id": "TB-9", "serial": "sn-1003297"},
            {"tool_id": "TB-9", "serial": "SN-9003297", "kind": ""},
            {"tool_id": "TB-9", "serial": "SN-9003297", "name": ""},
            {"tool_id": "TB-9", "serial": ""},
            {"tool_id": "TB-9", "serial": "SN-9003297", "location": ""},
            {"tool_id": "TB-9", "serial": "SN-9003297", "interval_days": ""},
            {"tool_id": "TB-9", "serial": "SN-9003297", "interval_days": "0"},
            {"tool_id": "TB-9", "serial": "SN-9003297", "interval_basis": ""},
            {"tool_id": "TB-9", "serial": "SN-9003297", "decided_by": ""},
            {"tool_id": "TB-9", "serial": "SN-9003297", "site_id": "99"},
        ]
        for over in bad_tools:
            fields = {
                "tool_id": "TB-1",
                "site_id": "1",
                "kind": "power",
                "name": "angle grinder3297",
                "serial": "SN-1003297",
                "location": "Tool store A3297",
                "interval_days": "30",
                "interval_basis": "site tool plan3297",
                "decided_by": "Mona3297",
                "in_service_date": "2027-01-01",
                "notes": "",
            }
            fields.update(over)
            status, _h, body = self.c.post("/tool-board", fields)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn("nothing was stored", body, over)
        bad_inspections = [
            {"inspection_id": "ti-1", "inspected_date": "2027-03-01"},
            {"inspection_id": "TI-9", "inspected_date": "2027-02-20"},
            {
                "inspection_id": "TI-9",
                "inspected_date": "2027-03-01",
                "result": "fail",
                "defect": "",
            },
            {
                "inspection_id": "TI-9",
                "inspected_date": "2027-03-01",
                "result": "pass",
                "defect": "cracked housing3297",
            },
            {
                "inspection_id": "TI-9",
                "inspected_date": "2027-03-01",
                "result": "pass",
                "guard_state": "missing",
            },
            {
                "inspection_id": "TI-9",
                "inspected_date": "2027-03-01",
                "guard_state": "",
            },
            {"inspection_id": "TI-9", "inspected_date": "2026-12-31"},
            {"inspection_id": "TI-9", "inspected_date": "2027-03-11"},
            {"inspection_id": "TI-9", "inspected_date": "2027-03-01", "result": ""},
            {"inspection_id": "TI-9", "inspected_date": "2027-03-01", "inspector": ""},
        ]
        for over in bad_inspections:
            fields = {
                "form": "inspect",
                "inspection_id": "TI-1",
                "inspected_date": "2027-02-20",
                "inspector": "Omar3297",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            }
            fields.update(over)
            status, _h, body = self.c.post("/tool-board/1", fields)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn("nothing was stored", body, over)
        self.assertEqual(self.counts(), before)


if __name__ == "__main__":
    unittest.main()
