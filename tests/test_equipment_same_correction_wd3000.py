"""Equipment correction with recorded values refused (wd3000).

Worked figures first (today 2027-01-11): HN-3000 kind "harnes",
description "fall arrest harness3000", Alpha Yard3000, basis days,
interval 30, pass 2026-12-20 -> next due 2027-01-19, cleared 1.
Submitting the correction form with every recorded value unchanged
must be refused by name and write no history. Correcting kind to
"harness" with a reason writes one history line; resubmitting that
same form must be refused by name, history still one line, due date
and cleared stand. Before the fix the identical form was accepted
and appended a reason-only note plus an audit "kind X -> X" line.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EquipmentSameCorrection3000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Same Co3000",
                "import_date_format": "DMY",
                "hours_grain": "site",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard3000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "HN-3000",
                "kind": "harnes",
                "description": "fall arrest harness3000",
                "site": "Alpha Yard3000",
                "basis": "days",
                "interval_days": "30",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id='HN-3000'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-20",
                "inspector": "Dina3000",
                "result": "pass",
                "notes": "",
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

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "kind": "harnes",
            "description": "fall arrest harness3000",
            "basis": "days",
            "interval_days": "30",
            "site": "Alpha Yard3000",
            "reason": "checked against the tag3000",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/equipment/{self.pk}/correct", fields)
        return status, str(body)

    def note(self) -> str:
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/equipment.csv"))))
        row = next(r for r in rows if r["item_id"] == "HN-3000")
        return row["correction_note"]

    def test_identical_correction_refused_history_stands(self) -> None:
        page = self.get_ok("/equipment")
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)

        status, body = self.correct()
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertEqual(self.note(), "")

        status, _body = self.correct(
            kind="harness", reason="kind3000 typed from the tag"
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.note().count("harnes -> harness"), 1)

        status, body = self.correct(
            kind="harness", reason="kind3000 typed from the tag"
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("already stands", body)
        self.assertEqual(self.note().count("harnes -> harness"), 1)
        self.assertEqual(self.note().count("kind3000 typed from the tag"), 1)

        page = self.get_ok("/equipment")
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)


if __name__ == "__main__":
    unittest.main()
