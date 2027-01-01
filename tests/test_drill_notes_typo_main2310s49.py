"""Drill notes typo corrected from its screen (main2310-site-49).

Hand expectation, written before running. Today 2027-01-11.
Drill DR-2310S49A held 2027-01-06, fire, expected 3, accounted 2,
missing 1, evacuation 240, cadence 30, next due 2027-02-05, notes
typed "second alarm silent2310S49" (real: the second alarm sounded).
Drill DR-2310S49B stands identical in every other value with notes
"second alarm sounded2310S49". Correcting A with its recorded notes
and all else the same, correcting A notes onto B's notes, and
correcting with no reason are refused, nothing stored. Correcting A
notes to "second alarm sounded, stairwell clear2310S49" stands:
detail carries them, counts and next due stand, old -> new in the
note. Clearing the notes blank with a reason then stands, the
cleared words kept in the correction note.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillNotesTypoMain2310S49Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S49",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        for drill_id, notes in (
            ("DR-2310S49A", "second alarm silent2310S49"),
            ("DR-2310S49B", "second alarm sounded2310S49"),
        ):
            self.post_ok(
                "/drills",
                {
                    "drill_id": drill_id,
                    "site_id": "1",
                    "drill_date": "2027-01-06",
                    "kind": "fire",
                    "conducted_by": "Omar2310S49",
                    "scenario": "warehouse alarm",
                    "assembly_point": "Gate B",
                    "evacuation_seconds": "240",
                    "expected_headcount": "3",
                    "accounted_headcount": "2",
                    "cadence_days": "30",
                    "notes": notes,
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
            "site_id": "1",
            "drill_date": "2027-01-06",
            "kind": "fire",
            "conducted_by": "Omar2310S49",
            "scenario": "warehouse alarm",
            "assembly_point": "Gate B",
            "evacuation_seconds": "240",
            "expected_headcount": "3",
            "accounted_headcount": "2",
            "cadence_days": "30",
            "notes": "second alarm sounded, stairwell clear2310S49",
            "reason": "notes typed wrong2310S49",
            "actor": "Manager2310S49",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        return fields

    def test_notes_typo_corrected_on_screen(self) -> None:
        detail = self.get("/drills/1")
        self.assertIn("second alarm silent2310S49", detail)
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)
        self.assertIn("name='notes'", detail)

        body = self.post_ok(
            "/drills/1", self.correct(notes="second alarm silent2310S49")
        )
        self.assertIn("already stands", body)
        body = self.post_ok(
            "/drills/1", self.correct(notes="second alarm sounded2310S49")
        )
        self.assertIn("DR-2310S49B", body)
        body = self.post_ok("/drills/1", self.correct(reason=""))
        self.assertIn("reason is empty", body)
        detail = self.get("/drills/1")
        self.assertIn("second alarm silent2310S49", detail)

        self.post_ok("/drills/1", self.correct())
        detail = self.get("/drills/1")
        self.assertIn("second alarm sounded, stairwell clear2310S49", detail)
        self.assertIn(
            "notes &#x27;second alarm silent2310S49&#x27; to "
            "&#x27;second alarm sounded, stairwell clear2310S49&#x27;",
            detail,
        )
        self.assertIn("missing 1", detail)
        self.assertIn("next drill due 2027-02-05", detail)

        self.post_ok(
            "/drills/1",
            self.correct(notes="", reason="note belonged to another drill2310S49"),
        )
        detail = self.get("/drills/1")
        self.assertIn(
            "notes &#x27;second alarm sounded, stairwell "
            "clear2310S49&#x27; to &#x27;&#x27;",
            detail,
        )
        self.assertIn("missing 1", detail)


if __name__ == "__main__":
    unittest.main()
