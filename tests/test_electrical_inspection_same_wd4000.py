"""Electrical inspection correction with recorded values refused.

Hand calculation first (today 2027-01-11): EL-4000 interval 7 days
entered, in service 2026-12-01, inspection EI-4000 pass 2027-01-04
by Saraa4000, so next due 2027-01-11, due today. Resubmitting the
inspection correction form with every recorded value must be
refused by name and write no history. Correcting the inspector
spelling to Sara4000 writes one history line, due date stands;
resubmitting that form is refused, history still one line.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalInspectionSameWd4000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha4000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": "EL-4000",
                "site_id": "1",
                "kind": "distribution_panel",
                "location": "Gate cabin4000",
                "interval_days": "7",
                "interval_basis": "site electrical plan4000",
                "decided_by": "Omar4000",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )
        self.post_ok(
            "/electrical-board/1",
            {
                "form": "inspect",
                "inspection_id": "EI-4000",
                "inspected_date": "2027-01-04",
                "inspector": "Saraa4000",
                "result": "pass",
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

    def correct(self, **over: str) -> str:
        fields = {
            "form": "correct_inspection",
            "inspection_pk": "1",
            "inspected_date": "2027-01-04",
            "inspector": "Saraa4000",
            "result": "pass",
            "defect": "",
            "notes": "",
            "reason": "checked4000",
            "actor": "Lead4000",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return self.post_ok("/electrical-board/1", fields)

    def test_same_correction_refused_history_stands(self) -> None:
        refused = self.correct()
        self.assertIn("already stands with these values", refused)
        self.assertEqual(
            self.sql("SELECT inspector, correction_note FROM electrical_inspections"),
            [("Saraa4000", "")],
        )

        self.correct(inspector="Sara4000", reason="roster spelling4000")
        rows = self.sql("SELECT inspector, correction_note FROM electrical_inspections")
        self.assertEqual(rows[0][0], "Sara4000")
        self.assertIn("inspector Saraa4000 -> Sara4000", rows[0][1])
        self.assertNotIn("no field changed", rows[0][1])

        refused = self.correct(inspector="Sara4000", reason="again4000")
        self.assertIn("already stands with these values", refused)
        self.assertEqual(
            self.sql("SELECT inspector, correction_note FROM electrical_inspections"),
            rows,
        )


if __name__ == "__main__":
    unittest.main()
