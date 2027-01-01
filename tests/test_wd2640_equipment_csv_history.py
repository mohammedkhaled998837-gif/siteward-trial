"""Equipment correction history named in CSV export (wd2640).

Hand calculation first (today 2027-01-11): HN-2640 registered kind
"harnes", description "fall arest harness2640", Alpha Yard2640,
every 30 days, pass 2026-12-20 -> next due 2027-01-19, cleared 1.
Correcting kind to "harness" and description to "fall arrest
harness2640" with a reason, then interval 30 -> 45 days with a
second reason, moves next due to 2027-02-03 (2026-12-20 + 45 days)
and cleared stays 1. The register CSV row must name both
corrections old -> new with their reasons in a correction_note
column, so corrected values do not read as first recorded. Blank
kind and no reason are refused by name and store nothing. Before
the fix the history was on the equipment screen only and the CSV
had no correction_note column.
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


class EquipmentCsvHistory2640Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Csv Co2640",
                "import_date_format": "DMY",
                "hours_grain": "site",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2640",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/equipment",
            {
                "item_id": "HN-2640",
                "kind": "harnes",
                "description": "fall arest harness2640",
                "site": "Alpha Yard2640",
                "basis": "days",
                "interval_days": "30",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = conn.execute(
            "SELECT id FROM equipment_items WHERE item_id='HN-2640'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/equipment/{self.pk}/inspect",
            {
                "inspection_date": "2026-12-20",
                "inspector": "Dina2640",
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
            "kind": "harness",
            "description": "fall arrest harness2640",
            "basis": "days",
            "interval_days": "30",
            "site": "Alpha Yard2640",
            "reason": "kind2640 typed from the tag",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/equipment/{self.pk}/correct", fields)
        return status, str(body)

    def test_correction_history_named_in_csv_counts_stand(self) -> None:
        page = self.get_ok("/equipment")
        self.assertIn("next due: 2027-01-19", page)
        self.assertIn("cleared: 1", page)

        for over in ({"kind": ""}, {"reason": ""}):
            status, _body = self.correct(**over)
            self.assertTrue(status.startswith("400"), status)
        self.assertIn("harnes", self.get_ok("/equipment.csv"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.correct(
            interval_days="45", reason="maker interval2640 is 45 days"
        )
        self.assertTrue(status.startswith("303"), status)

        page = self.get_ok("/equipment")
        self.assertIn("next due: 2027-02-03", page)
        self.assertIn("cleared: 1", page)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/equipment.csv"))))
        row = next(r for r in rows if r["item_id"] == "HN-2640")
        self.assertEqual(row["kind"], "harness")
        self.assertEqual(row["description"], "fall arrest harness2640")
        self.assertEqual(row["interval_days"], "45")
        self.assertEqual(row["next_due"], "2027-02-03")
        self.assertEqual(row["last_inspection_date"], "2026-12-20")
        self.assertEqual(row["last_result"], "pass")
        note = row["correction_note"]
        self.assertIn("harnes -> harness", note)
        self.assertIn("fall arest harness2640 -> fall arrest harness2640", note)
        self.assertIn("kind2640 typed from the tag", note)
        self.assertIn("30 -> 45", note)
        self.assertIn("maker interval2640 is 45 days", note)


if __name__ == "__main__":
    unittest.main()
