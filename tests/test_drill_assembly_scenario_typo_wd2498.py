"""Drill assembly point and scenario typos corrected (wd2498).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2498 held 2027-01-05, cadence 90 days, next due
2027-04-05, evacuation 240 seconds, expected 25, accounted 23,
missing 2. Scenario typed "kitchen fier2498" and assembly point
typed "Gate B2498 nrth"; correcting both spellings with a written
reason names the old spellings in the correction note, screen and
CSV carry the corrected words, and no count, time, status or due
date moves. Blank scenario, blank assembly point and a correction
with no reason are refused, nothing changes.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillAssemblyScenarioTypoWd2498Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2498",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2498",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona2498",
                "scenario": "kitchen fier2498",
                "assembly_point": "Gate B2498 nrth",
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
            "conducted_by": "Mona2498",
            "scenario": "kitchen fire2498",
            "assembly_point": "Gate B2498 north",
            "evacuation_seconds": "240",
            "expected_headcount": "25",
            "accounted_headcount": "23",
            "reason": "words typed wrong2498",
            "actor": "Manager2498",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_typos_corrected_counts_unchanged(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("Scenario: kitchen fier2498", detail)
        self.assertIn("Assembly point: Gate B2498 nrth", detail)
        self.assertIn("name='scenario'", detail)
        self.assertIn("name='assembly_point'", detail)

        self.post_ok("/drills/1", self.correct(scenario=""))
        self.assertIn("Scenario: kitchen fier2498", self.get("/drills/1"))
        self.post_ok("/drills/1", self.correct(assembly_point=""))
        self.assertIn("Assembly point: Gate B2498 nrth", self.get("/drills/1"))
        self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("Scenario: kitchen fier2498", self.get("/drills/1"))

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("Scenario: kitchen fire2498", detail)
        self.assertIn("Assembly point: Gate B2498 north", detail)
        self.assertIn("kitchen fier2498", detail)  # old spelling kept named
        self.assertIn("Gate B2498 nrth", detail)  # old spelling kept named
        self.assertIn("words typed wrong2498", detail)
        self.assertIn("Status: <b>held</b>", detail)
        self.assertIn("Evacuation: 240 seconds", detail)
        self.assertIn("expected 25", detail)
        self.assertIn("accounted 23", detail)
        self.assertIn("missing 2", detail)
        self.assertIn("next drill due 2027-04-05", detail)
        csv = self.get("/drills/1.csv")
        self.assertIn("kitchen fire2498", csv)
        self.assertIn("Gate B2498 north", csv)
        # wd2540: the CSV now carries the correction note, so the
        # old spellings are named there as old -> new history
        # instead of vanishing from the export; no number changed.
        self.assertIn("kitchen fier2498", csv)
        self.assertIn("Gate B2498 nrth", csv)


if __name__ == "__main__":
    unittest.main()
