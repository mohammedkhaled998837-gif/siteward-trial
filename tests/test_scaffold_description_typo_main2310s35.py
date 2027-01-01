"""Scaffold description typo corrected from the scaffold screen.

Hand calculation first (today 2027-01-11):
- SC-2310S35A erected 2027-01-04, interval 7 days, pass
  inspection 2027-01-04, so next due 2027-01-11: due today.
- Description recorded "Loading platfrom2310S35"; the scaffold
  is the "Loading platform2310S35".
- Correcting only the description with a written reason keeps
  due 2027-01-11, due-today status and the inspection standing,
  names old -> new with the reason, and the CSV carries the
  corrected description.
- SC-2310S35B identical except description "Stair tower2310S35":
  correcting A onto that description is refused naming B.
- Blank, unchanged and no-reason corrections are refused by
  name and store nothing.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldDescriptionTypoMain2310S35Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S35",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.pk = self.record("SC-2310S35A", "Loading platfrom2310S35")
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Omar2310S35",
                "result": "pass",
                "findings": "Complete2310S35",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def record(self, tag: str, description: str) -> int:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag,
                "site_id": "1",
                "location": "North2310S35",
                "description": description,
                "erected_date": "2027-01-04",
                "competent_person": "Omar2310S35",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = int(
            conn.execute("SELECT id FROM scaffolds WHERE tag_id=?", (tag,)).fetchone()[
                0
            ]
        )
        conn.close()
        return pk

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def descriptions(self) -> Any:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT tag_id, description FROM scaffolds ORDER BY id"
        ).fetchall()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_description",
            "description": "Loading platform2310S35",
            "reason": "typed wrong at recording2310S35",
            "actor": "Lead2310S35",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/scaffolds/{self.pk}", fields)
        return str(status), str(body)

    def test_description_typo_corrected_due_stands(self) -> None:
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("correct_description", detail)
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.descriptions(), [("SC-2310S35A", "Loading platform2310S35")]
        )

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("Description: Loading platform2310S35", detail)
        self.assertIn("Loading platfrom2310S35", detail)
        self.assertIn("typed wrong at recording2310S35", detail)
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("Status: <b>due today</b>", detail)
        self.assertIn("Complete2310S35", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["description"], "Loading platform2310S35")
        self.assertEqual(rows[0]["next_inspection_due"], "2027-01-11")
        self.assertEqual(rows[0]["status"], "due today")

        self.record("SC-2310S35B", "Stair tower2310S35")
        status, body = self.correct(description="Stair tower2310S35")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("SC-2310S35B", body)

        for over, needle in (
            ({"description": ""}, "description is empty"),
            ({"description": "Loading platform2310S35"}, "unchanged"),
            ({"reason": ""}, "reason is empty"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
        self.assertEqual(
            self.descriptions(),
            [
                ("SC-2310S35A", "Loading platform2310S35"),
                ("SC-2310S35B", "Stair tower2310S35"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
