"""Drill cadence corrected from its screen (main1855-site-5).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-1855S5 held 2027-01-06, evacuation 240 seconds,
expected 42, accounted 40, missing 2, cadence typed 365 days,
so next due reads 2028-01-06. Correcting cadence 365 to 30
with a written reason stands: cadence every 30 days, next due
2027-02-05 (2027-01-06 + 30 days), note names 365 to 30,
counts unchanged. Blank cadence, cadence 0 and correcting to
the standing 30 again are refused, nothing stored.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillCadenceCorrectMain1855S5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1855S5",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-1855S5",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Omar1855S5",
                "scenario": "warehouse fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "240",
                "expected_headcount": "42",
                "accounted_headcount": "40",
                "cadence_days": "365",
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
            "conducted_by": "Omar1855S5",
            "scenario": "warehouse fire",
            "assembly_point": "Gate A",
            "evacuation_seconds": "240",
            "expected_headcount": "42",
            "accounted_headcount": "40",
            "cadence_days": "30",
            "reason": "cadence typed as a year1855S5",
            "actor": "Manager1855S5",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_cadence_typo_corrected_next_due_moves(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("Cadence: every 365 days", detail)
        self.assertIn("next drill due 2028-01-06", detail)
        self.assertIn("name='cadence_days'", detail)

        self.post_ok("/drills/1", self.correct(cadence_days=""))
        self.assertIn("every 365 days", self.get("/drills/1"))
        self.post_ok("/drills/1", self.correct(cadence_days="0"))
        self.assertIn("every 365 days", self.get("/drills/1"))

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("Cadence: every 30 days", detail)
        self.assertIn("next drill due 2027-02-05", detail)
        self.assertIn("cadence 365 to 30", detail)
        self.assertIn("expected 42", detail)
        self.assertIn("accounted 40", detail)
        self.assertIn("missing 2", detail)

        _status, _h, body = self.c.post("/drills/1", self.correct())
        self.assertIn("already stands with these values", str(body))
        self.assertIn("every 30 days", self.get("/drills/1"))


if __name__ == "__main__":
    unittest.main()
