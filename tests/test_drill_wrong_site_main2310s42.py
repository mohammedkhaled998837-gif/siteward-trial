"""Drill recorded at the wrong site corrected (main2310-site-42).

Hand expectation, written before running. Today 2027-01-12.
Alpha2310S42 (wrong pick) and Beta2310S42 (real site) opened
2026-12-01; Delta2310S42 opened 2027-01-07. Drill DR-2310S42
recorded on Alpha, held 2027-01-06, expected 3, accounted 2,
missing 1, evacuation 240, cadence 30, next due 2027-02-05.
Blank site, unknown site 999, Delta (opened after the drill),
Alpha with all else the same, and no reason are refused, nothing
stored. An identical live drill on Beta blocks correcting onto
Beta, named; after it is withdrawn the correction to Beta stands:
detail and CSV carry Beta, counts and next due stand, old -> new
site in the note. After a finding converts to action
Fix sign2310S42, correcting the site back is refused naming it.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillWrongSiteMain2310S42Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 12)))
        for name, opened in (
            ("Alpha2310S42", "2026-12-01"),
            ("Beta2310S42", "2026-12-01"),
            ("Delta2310S42", "2027-01-07"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.record_drill("DR-2310S42", "1")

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

    def record_drill(self, drill_id: str, site_id: str) -> None:
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": site_id,
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Omar2310S42",
                "scenario": "warehouse alarm",
                "assembly_point": "Gate B",
                "evacuation_seconds": "240",
                "expected_headcount": "3",
                "accounted_headcount": "2",
                "cadence_days": "30",
                "notes": "",
            },
        )

    def correct(self, **over: str) -> dict[str, str]:
        fields = {
            "form": "correct",
            "site_id": "2",
            "drill_date": "2027-01-06",
            "kind": "fire",
            "conducted_by": "Omar2310S42",
            "scenario": "warehouse alarm",
            "assembly_point": "Gate B",
            "evacuation_seconds": "240",
            "expected_headcount": "3",
            "accounted_headcount": "2",
            "cadence_days": "30",
            "reason": "wrong site picked2310S42",
            "actor": "Manager2310S42",
            "event_date": "2027-01-12",
        }
        fields.update(over)
        return fields

    def test_wrong_site_corrected_on_screen(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("Site: Alpha2310S42", detail)
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)
        self.assertIn("name='site_id'", detail)

        body = self.post_ok("/drills/1", self.correct(site_id=""))
        self.assertIn("site_id", body)
        body = self.post_ok("/drills/1", self.correct(site_id="999"))
        self.assertIn("999", body)
        body = self.post_ok("/drills/1", self.correct(site_id="3"))
        self.assertIn("Delta2310S42", body)
        body = self.post_ok("/drills/1", self.correct(site_id="1"))
        self.assertIn("already stands", body)
        body = self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("reason is empty", body)
        self.assertIn("Site: Alpha2310S42", self.get("/drills/1"))

        self.record_drill("DR2-2310S42", "2")
        body = self.post_ok("/drills/1", self.correct())
        self.assertIn("DR2-2310S42", body)
        self.assertIn("Site: Alpha2310S42", self.get("/drills/1"))
        self.post_ok(
            "/drills/2",
            {
                "form": "withdraw",
                "reason": "entered twice2310S42",
                "actor": "Manager2310S42",
                "event_date": "2027-01-12",
            },
        )

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("Site: Beta2310S42", detail)
        self.assertIn("site Alpha2310S42 to Beta2310S42", detail)
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)
        csv_text = self.get("/drills.csv")
        self.assertIn("DR-2310S42", csv_text)
        self.assertIn("Beta2310S42", csv_text)

        self.post_ok(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Gate B sign2310S42",
                "owner": "Mona2310S42",
                "due_date": "2027-01-20",
            },
        )
        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": "1",
                "title": "Fix sign2310S42",
                "owner": "Mona2310S42",
                "due_date": "2027-01-20",
            },
        )
        body = self.post_ok("/drills/1", self.correct(site_id="1"))
        self.assertIn("Fix sign2310S42", body)
        self.assertIn("Site: Beta2310S42", self.get("/drills/1"))


if __name__ == "__main__":
    unittest.main()
