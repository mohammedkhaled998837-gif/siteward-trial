"""Scaffold interval correction with the recorded value refused.

Hand calculation first (today 2027-01-11):
- SC-3100 erected 2027-01-04, entered interval 7 days, pass
  inspection 2027-01-04, so next due 2027-01-11: due today.
- Resubmitting the interval correction form with the recorded
  7 (or 07) and a written reason must be refused by name and
  write no correction history; due and status stand.
- A real correction 7 -> 14 with a reason moves due to
  2027-01-04 + 14 = 2027-01-18 and writes one history line;
  resubmitting 14 is refused and the history stays one line.
- Blank interval and no reason are refused by name and store
  nothing.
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


class ScaffoldIntervalSameWd3100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard3100",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-3100",
                "site_id": "1",
                "location": "North elevation3100",
                "description": "Tube and coupler3100",
                "erected_date": "2027-01-04",
                "competent_person": "Omar3100",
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
                "competent_person": "Omar3100",
                "result": "pass",
                "findings": "Complete3100",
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
            "SELECT inspection_interval_days, correction_note FROM scaffolds"
        ).fetchone()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct",
            "inspection_interval_days": "7",
            "reason": "interval on the tag card3100",
            "actor": "Lead3100",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/scaffolds/{self.pk}", fields)
        return str(status), str(body)

    def test_recorded_interval_refused_history_stands(self) -> None:
        for value in ("7", "07"):
            status, body = self.correct(inspection_interval_days=value)
            self.assertTrue(status.startswith("200"), (value, status))
            self.assertIn("already stands", body)
            self.assertEqual(self.row(), (7, ""))

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("Status: <b>due today</b>", detail)

        status, _body = self.correct(
            inspection_interval_days="14",
            reason="weekly card was wrong3100",
        )
        self.assertTrue(status.startswith("303"), status)
        interval, note = self.row()
        self.assertEqual(interval, 14)
        self.assertIn("inspection_interval_days 7 -> 14", note)
        self.assertIn("weekly card was wrong3100", note)

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-18", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["next_inspection_due"], "2027-01-18")

        for over, needle in (
            ({"inspection_interval_days": "14"}, "already stands"),
            ({"inspection_interval_days": ""}, "inspection_interval_days"),
            ({"inspection_interval_days": "21", "reason": ""}, "reason is empty"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
            self.assertEqual(self.row(), (14, note))


if __name__ == "__main__":
    unittest.main()
