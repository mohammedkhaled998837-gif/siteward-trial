"""Electrical inspection board: panels/supplies/generators due board.

Hand calculation first (today 2027-03-10):
- EB-1 panel interval 30, pass 2027-02-20 -> due 2027-03-22 current.
- EB-2 temporary supply interval 14, pass 2027-02-24 ->
  due 2027-03-10 due today.
- EB-3 generator interval 30, pass 2027-01-20 ->
  due 2027-02-19 overdue 19 days.
- EB-4 panel interval 7, fail 2027-03-09 -> failed do-not-use.
- EB-5 generator interval 30 in-service 2027-02-25, no inspection
  -> never inspected, due 2027-03-27.
Live 5, current 1, due today 1, overdue 1, failed 1, never 1,
current share 20.00%. Pass EB-4 2027-03-10 -> due 2027-03-17:
current 2, failed 0, 40.00%. Correct EB-3 interval 30->60:
due 2027-03-21 current 3, overdue 0, 60.00%. Withdraw EB-5:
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


class ElectricalBoard3247Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 3, 10)))
        self.post_ok(
            "/sites",
            {
                "name": "Electrical Site3247",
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

    def install(self, **over: str) -> None:
        fields = {
            "installation_id": "EB-1",
            "site_id": "1",
            "kind": "distribution_panel",
            "location": "Block A riser3247",
            "interval_days": "30",
            "interval_basis": "site electrical plan3247",
            "decided_by": "Mona3247",
            "in_service_date": "2027-01-01",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/electrical-board", fields)

    def inspect(self, pk: int, **over: str) -> None:
        fields = {
            "form": "inspect",
            "inspection_id": "EI-1",
            "inspected_date": "2027-02-20",
            "inspector": "Omar3247",
            "result": "pass",
            "defect": "",
            "notes": "",
        }
        fields.update(over)
        self.post_ok(f"/electrical-board/{pk}", fields)

    def counts(self) -> tuple[int, int]:
        return (
            self.sql("SELECT COUNT(*) FROM electrical_installations")[0][0],
            self.sql("SELECT COUNT(*) FROM electrical_inspections")[0][0],
        )

    def test_board_hand_calc(self) -> None:
        body = self.get_ok("/electrical-board")
        self.assertIn("Live electrical installations: 0", body)
        self.assertIn("current share: undefined", body)
        self.install()
        self.inspect(1)
        self.install(
            installation_id="EB-2",
            kind="temporary_supply",
            location="=Yard feed3247",
            interval_days="14",
            in_service_date="2027-02-01",
        )
        self.inspect(2, inspection_id="EI-2", inspected_date="2027-02-24")
        self.install(
            installation_id="EB-3",
            kind="generator",
            location="Gate compound3247",
            in_service_date="2027-01-15",
        )
        self.inspect(3, inspection_id="EI-3", inspected_date="2027-01-20")
        self.install(
            installation_id="EB-4",
            location="Block B riser3247",
            interval_days="7",
            in_service_date="2027-03-01",
        )
        self.inspect(
            4,
            inspection_id="EI-4",
            inspected_date="2027-03-09",
            result="fail",
            defect="damaged enclosure3247",
        )
        self.install(
            installation_id="EB-5",
            kind="generator",
            location="Tower crane base3247",
            in_service_date="2027-02-25",
        )
        body = self.get_ok("/electrical-board")
        for text in (
            "Live electrical installations: 5",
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
        # A later pass clears the failed installation.
        self.inspect(4, inspection_id="EI-5", inspected_date="2027-03-10")
        body = self.get_ok("/electrical-board")
        self.assertIn("current: 2", body)
        self.assertIn("failed do-not-use: 0", body)
        self.assertIn("current share: 40.00%", body)
        self.assertIn("2027-03-17", body)
        # Correcting the entered interval moves the due date.
        self.post_ok(
            "/electrical-board/3",
            {
                "form": "correct",
                "kind": "generator",
                "location": "Gate compound3247",
                "interval_days": "60",
                "interval_basis": "site electrical plan3247 rev2",
                "decided_by": "Mona3247",
                "in_service_date": "2027-01-15",
                "notes": "",
                "reason": "plan revised3247",
                "actor": "Mona3247",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/electrical-board")
        self.assertIn("current: 3", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("current share: 60.00%", body)
        self.assertIn("2027-03-21", body)
        detail = self.get_ok("/electrical-board/3")
        self.assertIn("interval_days 30 -&gt; 60", detail)
        # Withdraw and restore the never-inspected generator.
        self.post_ok(
            "/electrical-board/5",
            {
                "form": "withdraw",
                "reason": "removed from site3247",
                "actor": "Mona3247",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/electrical-board")
        self.assertIn("Live electrical installations: 4", body)
        self.assertIn("never inspected: 0", body)
        self.assertIn("current share: 75.00%", body)
        self.post_ok(
            "/electrical-board/5",
            {
                "form": "restore",
                "reason": "back on site3247",
                "actor": "Mona3247",
                "event_date": "2027-03-10",
            },
        )
        body = self.get_ok("/electrical-board")
        self.assertIn("Live electrical installations: 5", body)
        self.assertIn("never inspected: 1", body)
        self.assertIn("current share: 60.00%", body)
        # Export: header + 5 rows, formula cell escaped.
        status, _h, body = self.c.request("GET", "/electrical-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 6)
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Yard feed3247", flat)

    def test_refusals_save_nothing(self) -> None:
        self.install()
        self.inspect(1)
        before = self.counts()
        bad_installs = [
            {"installation_id": "eb-1", "location": "Other3247"},
            {"installation_id": "EB-9", "location": "block a riser3247"},
            {"installation_id": "EB-9", "location": "New3247", "kind": ""},
            {"installation_id": "EB-9", "location": "New3247", "interval_days": ""},
            {"installation_id": "EB-9", "location": "New3247", "interval_days": "0"},
            {"installation_id": "EB-9", "location": "New3247", "interval_basis": ""},
            {"installation_id": "EB-9", "location": "New3247", "decided_by": ""},
            {"installation_id": "EB-9", "location": "", "kind": "generator"},
            {"installation_id": "EB-9", "location": "New3247", "site_id": "99"},
        ]
        for over in bad_installs:
            fields = {
                "installation_id": "EB-1",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Block A riser3247",
                "interval_days": "30",
                "interval_basis": "site electrical plan3247",
                "decided_by": "Mona3247",
                "in_service_date": "2027-01-01",
                "notes": "",
            }
            fields.update(over)
            status, _h, body = self.c.post("/electrical-board", fields)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn("nothing was stored", body, over)
        bad_inspections = [
            {"inspection_id": "ei-1", "inspected_date": "2027-03-01"},
            {"inspection_id": "EI-9", "inspected_date": "2027-02-20"},
            {
                "inspection_id": "EI-9",
                "inspected_date": "2027-03-01",
                "result": "fail",
                "defect": "",
            },
            {
                "inspection_id": "EI-9",
                "inspected_date": "2027-03-01",
                "result": "pass",
                "defect": "cracked cover3247",
            },
            {"inspection_id": "EI-9", "inspected_date": "2026-12-31"},
            {"inspection_id": "EI-9", "inspected_date": "2027-03-11"},
            {"inspection_id": "EI-9", "inspected_date": "2027-03-01", "result": ""},
            {"inspection_id": "EI-9", "inspected_date": "2027-03-01", "inspector": ""},
        ]
        for over in bad_inspections:
            fields = {
                "form": "inspect",
                "inspection_id": "EI-1",
                "inspected_date": "2027-02-20",
                "inspector": "Omar3247",
                "result": "pass",
                "defect": "",
                "notes": "",
            }
            fields.update(over)
            status, _h, body = self.c.post("/electrical-board/1", fields)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn("nothing was stored", body, over)
        self.assertEqual(self.counts(), before)


if __name__ == "__main__":
    unittest.main()
