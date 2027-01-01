"""Drill kind typo corrected from its screen (main2310-site-31).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2310S31 held 2027-01-06 typed kind fire (real: emergency
evacuation), expected 3, accounted 2, missing 1, evacuation 240,
cadence 30, next due 2027-02-05. Blank kind, unknown kind, kind
fire with all else the same, and no reason are refused, nothing
stored. Correcting kind to emergency evacuation stands: detail
and CSV carry it, counts and next due stand, old -> new in the
note. After a finding converts to action Fix sign2310S31,
correcting kind back to fire is refused naming that action.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillKindTypoMain2310S31Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S31",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2310S31",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Omar2310S31",
                "scenario": "warehouse alarm",
                "assembly_point": "Gate B",
                "evacuation_seconds": "240",
                "expected_headcount": "3",
                "accounted_headcount": "2",
                "cadence_days": "30",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status))
        return str(body)

    def correct(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct",
            "drill_date": "2027-01-06",
            "kind": "emergency evacuation",
            "conducted_by": "Omar2310S31",
            "scenario": "warehouse alarm",
            "assembly_point": "Gate B",
            "evacuation_seconds": "240",
            "expected_headcount": "3",
            "accounted_headcount": "2",
            "cadence_days": "30",
            "reason": "wrong kind chosen2310S31",
            "actor": "Manager2310S31",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_kind_typo_corrected_on_screen(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)

        body = self.post_ok("/drills/1", self.correct(kind=""))
        self.assertIn("kind", body)
        body = self.post_ok("/drills/1", self.correct(kind="flood2310S31"))
        self.assertIn("flood2310S31", body)
        body = self.post_ok("/drills/1", self.correct(kind="fire"))
        self.assertIn("already stands", body)
        body = self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("reason is empty", body)

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("emergency evacuation", detail)
        self.assertIn("kind fire to emergency evacuation", detail)
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)
        csv_text = self.get("/drills.csv")
        self.assertIn("DR-2310S31", csv_text)
        self.assertIn("emergency evacuation", csv_text)

        self.post_ok(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Gate B sign2310S31",
                "owner": "Mona2310S31",
                "due_date": "2027-01-20",
            },
        )
        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": "1",
                "title": "Fix sign2310S31",
                "owner": "Mona2310S31",
                "due_date": "2027-01-20",
            },
        )
        body = self.post_ok("/drills/1", self.correct(kind="fire"))
        self.assertIn("Fix sign2310S31", body)
        detail = self.get("/drills/1")
        self.assertIn("emergency evacuation", detail)


if __name__ == "__main__":
    unittest.main()
