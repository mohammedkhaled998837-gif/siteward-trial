"""Tool correction history named in CSV export, due date stands.

Hand calculation first (today 2027-01-11):
- TL-2527 angle grinder, location written "Gate cabni2527", interval
  7 days entered, in service 2027-01-04, pass inspection 2027-01-04
  guard present -> next due 2027-01-11, due today.
- Correcting the location spelling to "Gate cabin2527" with a written
  reason, then the name to "angle grinder 1252527" with a second
  reason, must leave the due date and status standing, and the CSV
  export must name both corrections old -> new with their reasons,
  so whoever receives the file does not see the corrected values as
  the first recording.
- A blank location and a correction without a reason are refused by
  name and nothing is stored.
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


class ToolHistoryWd2527Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tool Site2527",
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
        self.post_ok(
            "/tool-board",
            {
                "tool_id": "TL-2527",
                "site_id": "1",
                "kind": "power",
                "name": "angle grinder2527",
                "serial": "SN-2527",
                "location": "Gate cabni2527",
                "interval_days": "7",
                "interval_basis": "site tool plan2527",
                "decided_by": "Mona2527",
                "in_service_date": "2027-01-04",
                "notes": "",
            },
        )
        self.post_ok(
            "/tool-board/1",
            {
                "form": "inspect",
                "inspection_id": "TI-2527",
                "inspected_date": "2027-01-04",
                "inspector": "Omar2527",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )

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

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct",
            "kind": "power",
            "name": "angle grinder2527",
            "serial": "SN-2527",
            "location": "Gate cabni2527",
            "interval_days": "7",
            "interval_basis": "site tool plan2527",
            "decided_by": "Mona2527",
            "in_service_date": "2027-01-04",
            "notes": "",
            "reason": "spelling2527",
            "actor": "Mona2527",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok("/tool-board/1", fields)

    def test_correction_history_named_in_csv_due_stands(self) -> None:
        board = self.get_ok("/tool-board")
        self.assertIn("due today: 1", board)
        self.assertIn("2027-01-11", board)

        self.correct(location="Gate cabin2527", reason="cabin sign2527")
        self.correct(
            name="angle grinder 1252527",
            location="Gate cabin2527",
            reason="plate reads 1252527",
        )

        detail = self.get_ok("/tool-board/1")
        self.assertIn("Gate cabni2527", detail)
        self.assertIn("Gate cabin2527", detail)

        status, _h, body = self.c.request("GET", "/tool-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["location"], "Gate cabin2527")
        self.assertEqual(row["next_due"], "2027-01-11")
        note = row["correction_note"]
        self.assertIn("Gate cabni2527 -> Gate cabin2527", note)
        self.assertIn("cabin sign2527", note)
        self.assertIn("angle grinder2527 -> angle grinder 1252527", note)
        self.assertIn("plate reads 1252527", note)

        before = self.sql("SELECT location, name, correction_note FROM tools")
        refused = self.correct(location="", reason="blank2527")
        self.assertIn("location", refused.lower())
        refused = self.correct(location="Gate cabin2527", reason="")
        self.assertIn("reason", refused.lower())
        self.assertEqual(
            self.sql("SELECT location, name, correction_note FROM tools"), before
        )


if __name__ == "__main__":
    unittest.main()
