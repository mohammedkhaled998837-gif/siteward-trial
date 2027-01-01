"""Drill conductor name typo corrected from screen (wd2457).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2457 held 2027-01-05, cadence 90 days, next due
2027-04-05, evacuation 180 seconds, expected 20, accounted 20,
missing 0. Conducted by typed "Monaa2457"; correcting it to
"Mona2457" with a written reason names the old spelling in the
correction note, screen and CSV carry the corrected name, and
no count, time or due date moves. Blank conductor and a
correction with no reason are refused, nothing changes.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillConductorTypoWd2457Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2457",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2457",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Monaa2457",
                "scenario": "warehouse fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "20",
                "accounted_headcount": "20",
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
            "conducted_by": "Mona2457",
            "evacuation_seconds": "180",
            "expected_headcount": "20",
            "accounted_headcount": "20",
            "reason": "name typed with a double letter2457",
            "actor": "Manager2457",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_conductor_typo_corrected_counts_unchanged(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("Conducted by: Monaa2457", detail)
        self.assertIn("name='conducted_by'", detail)

        self.post_ok("/drills/1", self.correct(conducted_by=""))
        self.assertIn("Conducted by: Monaa2457", self.get("/drills/1"))
        self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("Conducted by: Monaa2457", self.get("/drills/1"))

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("Conducted by: Mona2457", detail)
        self.assertIn("Monaa2457", detail)  # old spelling kept named
        self.assertIn("double letter2457", detail)
        self.assertIn("Evacuation: 180 seconds", detail)
        self.assertIn("expected 20", detail)
        self.assertIn("accounted 20", detail)
        self.assertIn("missing 0", detail)
        self.assertIn("next drill due 2027-04-05", detail)
        csv = self.get("/drills/1.csv")
        self.assertIn("Mona2457", csv)
        # wd2540: the old spelling is named in the CSV
        # correction_note column, never as the conducted_by value.
        self.assertIn("conducted by Monaa2457 to Mona2457", csv)
        self.assertNotIn(",Monaa2457,", csv)


if __name__ == "__main__":
    unittest.main()
