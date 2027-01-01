"""Tool correction with recorded values refused (wd4300).

Hand expectation, written before running. Today 2027-01-11.
TL-4300 in "Store-A4300", interval 30 days entered, pass
2026-12-20 by "Omarr4300", so next due 2027-01-19 and the
tool is current. Submitting the tool correction form with
every recorded value (interval written 030), and the
inspection correction form with every recorded value, must
each be refused by name with no history written and due
date and status standing. Real corrections (location
Store-A4300 -> Store A4300, inspector Omarr4300 ->
Omar4300) with written reasons write one note each;
resubmitting either same form is refused and each note
stays one.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ToolSameCorrectionWd4300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha4300",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/tool-board",
            {
                "tool_id": "TL-4300",
                "site_id": "1",
                "kind": "power",
                "name": "angle grinder4300",
                "serial": "SN-4300",
                "location": "Store-A4300",
                "interval_days": "30",
                "interval_basis": "site tool plan4300",
                "decided_by": "Mona4300",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/tool-board/1",
            {
                "form": "inspect",
                "inspection_id": "TI-4300",
                "inspected_date": "2026-12-20",
                "inspector": "Omarr4300",
                "result": "pass",
                "guard_state": "present",
                "defect": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def correct_tool(self, **over: str) -> tuple[str, object, str]:
        fields = {
            "form": "correct",
            "kind": "power",
            "name": "angle grinder4300",
            "serial": "SN-4300",
            "location": "Store-A4300",
            "interval_days": "030",
            "interval_basis": "site tool plan4300",
            "decided_by": "Mona4300",
            "in_service_date": "2026-12-01",
            "notes": "",
            "reason": "checked against the tool label4300",
            "actor": "Lead4300",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.c.post("/tool-board/1", fields)

    def correct_inspection(self, **over: str) -> tuple[str, object, str]:
        fields = {
            "form": "correct_inspection",
            "inspection_pk": "1",
            "inspected_date": "2026-12-20",
            "inspector": "Omarr4300",
            "result": "pass",
            "guard_state": "present",
            "defect": "",
            "notes": "",
            "reason": "checked against the inspection sheet4300",
            "actor": "Lead4300",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.c.post("/tool-board/1", fields)

    def csv_row(self) -> dict[str, str]:
        status, _h, body = self.c.request("GET", "/tool-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_same_values_refused_history_stands(self) -> None:
        status, _h, body = self.correct_tool()
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        self.assertIn("TL-4300", body)
        row = self.csv_row()
        self.assertEqual(row["correction_note"], "")
        self.assertEqual(row["location"], "Store-A4300")
        self.assertEqual(row["next_due"], "2027-01-19")
        self.assertEqual(row["status"], "current")

        status, _h, body = self.correct_inspection()
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        self.assertIn("TI-4300", body)

        status, _h, _body = self.correct_tool(
            location="Store A4300",
            interval_days="30",
            reason="location typed with a hyphen4300",
        )
        self.assertTrue(status.startswith("303"), status)
        row = self.csv_row()
        self.assertEqual(row["location"], "Store A4300")
        self.assertIn("Store-A4300 -> Store A4300", row["correction_note"])
        self.assertEqual(row["next_due"], "2027-01-19")
        self.assertEqual(row["status"], "current")

        status, _h, body = self.correct_tool(
            location="Store A4300",
            interval_days="30",
            reason="location typed with a hyphen4300",
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        row = self.csv_row()
        self.assertEqual(
            row["correction_note"].count("location typed with a hyphen4300"), 1
        )
        self.assertNotIn("no field changed", row["correction_note"])

        status, _h, _body = self.correct_inspection(
            inspector="Omar4300", reason="inspector name typed long4300"
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, body = self.correct_inspection(
            inspector="Omar4300", reason="inspector name typed long4300"
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        status, _h, page = self.c.request("GET", "/tool-board/1")
        self.assertTrue(status.startswith("200"), status)
        self.assertEqual(page.count("inspector name typed long4300"), 1)
        self.assertNotIn("no field changed", page)


if __name__ == "__main__":
    unittest.main()
