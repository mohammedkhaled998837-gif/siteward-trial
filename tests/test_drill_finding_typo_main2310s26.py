"""Drill finding typo corrected from its screen (main2310-site-26).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2310S26 held 2027-01-06, expected 3, accounted 2,
missing 1, cadence 30, next due 2027-02-05. Finding A typed
"Gate B sign missng2310S26" owner Monaa2310S26 due 2027-01-09;
finding B "Stair light2310S26" owner Omar2310S26 due 2027-01-20.
Findings 2, overdue 1. Blank, same values, due 2027-01-05 (before
the drill), correcting A onto respelled B, and no reason are
refused, nothing stored. Correcting A to "Gate B sign
missing2310S26" owner Mona2310S26 due 2027-01-20 stands:
findings 2, overdue 0, old -> new in the note and the CSV.
After A converts to an action, correcting it is refused naming
the action and the corrected values stand.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillFindingTypoMain2310S26Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S26",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-2310S26",
                "site_id": "1",
                "drill_date": "2027-01-06",
                "kind": "fire",
                "conducted_by": "Omar2310S26",
                "scenario": "warehouse fire",
                "assembly_point": "Gate B",
                "evacuation_seconds": "240",
                "expected_headcount": "3",
                "accounted_headcount": "2",
                "cadence_days": "30",
                "notes": "",
            },
        )
        self.post_ok(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Gate B sign missng2310S26",
                "owner": "Monaa2310S26",
                "due_date": "2027-01-09",
            },
        )
        self.post_ok(
            "/drills/1",
            {
                "form": "finding",
                "finding": "Stair light2310S26",
                "owner": "Omar2310S26",
                "due_date": "2027-01-20",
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
            "form": "finding_correct",
            "finding_id": "1",
            "finding": "Gate B sign missing2310S26",
            "owner": "Mona2310S26",
            "due_date": "2027-01-20",
            "reason": "typed in haste2310S26",
            "actor": "Manager2310S26",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_finding_typo_corrected_on_screen(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("Findings: 2 · overdue findings: 1", detail)
        self.assertIn("Gate B sign missng2310S26", detail)
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)

        body = self.post_ok("/drills/1", self.correct(finding=""))
        self.assertIn("finding is empty", body)
        body = self.post_ok(
            "/drills/1",
            self.correct(
                finding="Gate B sign missng2310S26",
                owner="Monaa2310S26",
                due_date="2027-01-09",
            ),
        )
        self.assertIn("already stands", body)
        body = self.post_ok("/drills/1", self.correct(due_date="2027-01-05"))
        self.assertIn("before the drill date 2027-01-06", body)
        body = self.post_ok(
            "/drills/1",
            self.correct(
                finding="stair  light2310S26",
                owner="OMAR2310S26",
                due_date="2027-01-20",
            ),
        )
        self.assertIn("Stair light2310S26", body)
        self.assertIn("not counted twice", body)
        body = self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("reason is empty", body)
        detail = self.get("/drills/1")
        self.assertIn("Findings: 2 · overdue findings: 1", detail)
        self.assertIn("Monaa2310S26", detail)

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("Findings: 2 · overdue findings: 0", detail)
        self.assertIn("Gate B sign missing2310S26", detail)
        self.assertIn("Mona2310S26", detail)
        self.assertIn("missng2310S26", detail)  # old -> new note
        self.assertIn("Stair light2310S26", detail)
        csv_text = self.get("/drills/1.csv")
        self.assertIn("Gate B sign missing2310S26,Mona2310S26,2027-01-20", csv_text)

        self.post_ok(
            "/drills/1",
            {
                "form": "convert",
                "finding_id": "1",
                "title": "Replace Gate B sign2310S26",
                "owner": "Mona2310S26",
                "due_date": "2027-01-20",
            },
        )
        body = self.post_ok("/drills/1", self.correct(owner="Sara2310S26"))
        self.assertIn("Replace Gate B sign2310S26", body)
        detail = self.get("/drills/1")
        self.assertIn("Mona2310S26", detail)
        self.assertNotIn("Sara2310S26", detail)


if __name__ == "__main__":
    unittest.main()
