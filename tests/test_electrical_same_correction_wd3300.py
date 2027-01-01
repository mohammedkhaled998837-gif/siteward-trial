"""Electrical correction with recorded values refused (wd3300).

Hand expectation, written before running. Today 2027-01-11.
EL-3300 at "Gate cabin3300", interval 7 days entered, pass
2027-01-04, so next due 2027-01-11, due today. Submitting the
correction form with every recorded value (interval written
07) must be refused by name, the correction note stays empty
and due date and status stand. A real correction of the
location with a written reason writes one note naming
old -> new; resubmitting that same form is refused and the
note stays one.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalSameCorrectionWd3300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha3300",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EL-3300",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Gate cabin3300",
                "interval_days": "7",
                "interval_basis": "site electrical plan3300",
                "decided_by": "Omar3300",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": "EI-3300",
                "inspected_date": "2027-01-04",
                "inspector": "Sara3300",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def correct(self, **over: str) -> tuple[str, object, str]:
        fields = {
            "form": "correct",
            "kind": "distribution_panel",
            "location": "Gate cabin3300",
            "interval_days": "07",
            "interval_basis": "site electrical plan3300",
            "decided_by": "Omar3300",
            "in_service_date": "2026-12-01",
            "notes": "",
            "reason": "checked against the panel label3300",
            "actor": "Lead3300",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.c.post("/electrical-board/1", fields)

    def csv_row(self) -> dict[str, str]:
        status, _h, body = self.c.request("GET", "/electrical-board.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.DictReader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_same_values_refused_history_stands(self) -> None:
        status, _h, body = self.correct()
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        self.assertIn("EL-3300", body)
        row = self.csv_row()
        self.assertEqual(row["correction_note"], "")
        self.assertEqual(row["location"], "Gate cabin3300")
        self.assertEqual(row["next_due"], "2027-01-11")
        self.assertEqual(row["status"], "due today")

        status, _h, _body = self.correct(
            location="Gate cabin north3300",
            interval_days="7",
            reason="location typed short3300",
        )
        self.assertTrue(status.startswith("303"), status)
        row = self.csv_row()
        self.assertEqual(row["location"], "Gate cabin north3300")
        self.assertIn("Gate cabin3300 -> Gate cabin north3300", row["correction_note"])
        self.assertEqual(row["next_due"], "2027-01-11")
        self.assertEqual(row["status"], "due today")

        status, _h, body = self.correct(
            location="Gate cabin north3300",
            interval_days="7",
            reason="location typed short3300",
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        row = self.csv_row()
        self.assertEqual(row["correction_note"].count("location typed short3300"), 1)
        self.assertNotIn("no field changed", row["correction_note"])


if __name__ == "__main__":
    unittest.main()
