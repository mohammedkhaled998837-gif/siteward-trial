"""Safety-walk CSV names walk correction history.

Hand calculation before running (today 2027-01-11): walk
SW-7150 on 2027-01-08 by "Managerr7150", one finding due
2027-01-09 owner Omar7150: open 1, closed 0, overdue 1.
Correcting walked_by to Manager7150 must show old -> new on
screen and in the CSV walk_correction_note column, counts and
due date standing. A second walk with no findings exports a
row with as many cells as the header.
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


class WalkCsvHistoryWd7150Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Walk Site7150",
                "street_address": "1 Walk Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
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

    def walk_pk(self, walk_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM safety_walks WHERE walk_id=?", (walk_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def test_walk_correction_history_in_csv(self) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-7150",
                "site_id": "1",
                "walk_date": "2027-01-08",
                "walked_by": "Managerr7150",
                "area": "Levels 1-2",
                "notes": "",
            },
        )
        pk = self.walk_pk("SW-7150")
        self.post_ok(
            f"/safety-walk/{pk}",
            {
                "form": "add_finding",
                "finding_id": "F-7150-A",
                "location": "Stairwell7150",
                "description": "Guardrail gap7150",
                "priority": "fix this week7150",
                "owner": "Omar7150",
                "action_agreed": "Refit rail7150",
                "due_date": "2027-01-09",
            },
        )
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-7151",
                "site_id": "1",
                "walk_date": "2027-01-08",
                "walked_by": "Managerr7150",
                "area": "Roof7150",
                "notes": "",
            },
        )
        for walk_pk, area in (
            (pk, "Levels 1-2"),
            (self.walk_pk("SW-7151"), "Roof7150"),
        ):
            self.post_ok(
                f"/safety-walk/{walk_pk}",
                {
                    "form": "correct",
                    "walk_date": "2027-01-08",
                    "walked_by": "Manager7150",
                    "area": area,
                    "notes": "",
                    "reason": "walker name typo7150",
                    "actor": "Lead7150",
                    "event_date": "2027-01-11",
                },
            )
        detail = self.get_ok(f"/safety-walk/{pk}")
        self.assertIn("Managerr7150", detail)
        self.assertIn("Manager7150", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/safety-walk.csv"))))
        self.assertEqual(len(rows), 2)
        by_walk = {r["walk_id"]: r for r in rows}
        self.assertIn(
            "walked_by Managerr7150 -> Manager7150",
            by_walk["SW-7150"]["walk_correction_note"],
        )
        self.assertIn(
            "walker name typo7150", by_walk["SW-7150"]["walk_correction_note"]
        )
        self.assertEqual(by_walk["SW-7150"]["walked_by"], "Manager7150")
        self.assertEqual(by_walk["SW-7150"]["due_date"], "2027-01-09")
        self.assertEqual(by_walk["SW-7150"]["status"], "open")
        self.assertIn(
            "walked_by Managerr7150 -> Manager7150",
            by_walk["SW-7151"]["walk_correction_note"],
        )
        raw = list(csv.reader(io.StringIO(self.get_ok("/safety-walk.csv"))))
        self.assertTrue(all(len(r) == len(raw[0]) for r in raw), raw)


if __name__ == "__main__":
    unittest.main()
