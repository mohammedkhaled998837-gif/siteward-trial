"""Drill correction history in CSV export (wd2540).

Hand calculation first (today 2027-01-11): DR-2540 held
2027-01-05, cadence 90 days entered, next due 2027-04-05,
evacuation 240 seconds, expected 25, accounted 23, missing 2.
Scenario typed "kitchen fier2540", assembly "Gate B2540 nrth".
Correcting both spellings with a written reason must name
old -> new and the reason on the drill page and in the
/drills.csv and /drills/1.csv correction_note column; counts,
240 seconds, held status and due 2027-04-05 stand. A second
correction (conducted_by Mona2540 -> Mona Adel2540) must keep
the first correction named. Blank scenario and no reason are
refused by name, nothing stored.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillCsvHistoryWd2540Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2540",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2540",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona2540",
                "scenario": "kitchen fier2540",
                "assembly_point": "Gate B2540 nrth",
                "evacuation_seconds": "240",
                "expected_headcount": "25",
                "accounted_headcount": "23",
                "cadence_days": "90",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def correct(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct",
            "conducted_by": "Mona2540",
            "scenario": "kitchen fire2540",
            "assembly_point": "Gate B2540 north",
            "evacuation_seconds": "240",
            "expected_headcount": "25",
            "accounted_headcount": "23",
            "reason": "words typed wrong2540",
            "actor": "Manager2540",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def csv_row(self, path: str) -> dict[str, str]:
        rows = list(csv.DictReader(io.StringIO(self.get(path))))
        self.assertEqual(len(rows), 1)
        return rows[0]

    def test_correction_history_named_in_csv(self) -> None:
        self.post_ok("/drills/1", self.correct(scenario=""))
        self.assertIn("Scenario: kitchen fier2540", self.get("/drills/1"))
        self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("Scenario: kitchen fier2540", self.get("/drills/1"))

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("Scenario: kitchen fire2540", detail)
        self.assertIn("kitchen fier2540", detail)
        self.assertIn("missing 2", detail)
        self.assertIn("next drill due 2027-04-05", detail)

        for path in ("/drills.csv", "/drills/1.csv"):
            row = self.csv_row(path)
            self.assertEqual(row["scenario"], "kitchen fire2540")
            self.assertEqual(row["assembly_point"], "Gate B2540 north")
            self.assertEqual(row["evacuation_seconds"], "240")
            self.assertEqual(row["missing"], "2")
            self.assertEqual(row["next_drill_due"], "2027-04-05")
            self.assertEqual(row["status"], "held")
            self.assertIn("kitchen fier2540", row["correction_note"])
            self.assertIn("Gate B2540 nrth", row["correction_note"])
            self.assertIn("words typed wrong2540", row["correction_note"])

        self.post_ok(
            "/drills/1",
            self.correct(
                conducted_by="Mona Adel2540",
                reason="conductor full name2540",
            ),
        )
        row = self.csv_row("/drills/1.csv")
        self.assertEqual(row["conducted_by"], "Mona Adel2540")
        self.assertIn("kitchen fier2540", row["correction_note"])
        self.assertIn("Mona2540 to Mona Adel2540", row["correction_note"])


if __name__ == "__main__":
    unittest.main()
