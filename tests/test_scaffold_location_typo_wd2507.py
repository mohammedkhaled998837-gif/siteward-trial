"""Scaffold location spelling corrected from the scaffold screen.

Hand calculation first (today 2027-01-11):
- SC-2507 erected 2027-01-04, entered interval 7 days, pass
  inspection 2027-01-04, so next due 2027-01-11: due today.
- Location recorded "North elevatoin2507"; the tag card on the
  scaffold says "North elevation2507".
- Correcting only the spelling with a written reason must keep
  due 2027-01-11, due-today status and the recorded inspection
  standing, name old -> new with the reason on the scaffold
  page, and /scaffolds.csv must carry the corrected location
  with next_inspection_due 2027-01-11 and status due today.
- Blank location, the same location, and no reason are refused
  by name and store nothing.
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


class ScaffoldLocationTypoWd2507Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2507",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2507",
                "site_id": "1",
                "location": "North elevatoin2507",
                "description": "Tube and coupler2507",
                "erected_date": "2027-01-04",
                "competent_person": "Omar2507",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = int(conn.execute("SELECT id FROM scaffolds").fetchone()[0])
        conn.close()
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Omar2507",
                "result": "pass",
                "findings": "Complete2507",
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

    def row(self) -> Any:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT location, inspection_interval_days FROM scaffolds"
        ).fetchone()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_location",
            "location": "North elevation2507",
            "reason": "spelling on the tag card2507",
            "actor": "Lead2507",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/scaffolds/{self.pk}", fields)
        return str(status), str(body)

    def test_location_typo_corrected_due_stands(self) -> None:
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("North elevation2507", 7))

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("SC-2507 — North elevation2507", detail)
        self.assertIn("North elevatoin2507", detail)
        self.assertIn("spelling on the tag card2507", detail)
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("Status: <b>due today</b>", detail)
        self.assertIn("Complete2507", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "North elevation2507")
        self.assertEqual(rows[0]["next_inspection_due"], "2027-01-11")
        self.assertEqual(rows[0]["status"], "due today")

        for over, needle in (
            ({"location": ""}, "location is empty"),
            ({"location": "North elevation2507"}, "unchanged"),
            ({"reason": ""}, "reason is empty"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
            self.assertEqual(self.row(), ("North elevation2507", 7))


if __name__ == "__main__":
    unittest.main()
