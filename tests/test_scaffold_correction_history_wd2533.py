"""Scaffold correction history kept across corrections, named in CSV.

Hand calculation first (today 2027-01-11):
- SC-2533 erected 2027-01-04, entered interval 7 days, pass
  inspection 2027-01-04, so next due 2027-01-11: due today.
- Location recorded "North elevatoin2533"; the tag card says
  "North elevation2533". Correcting the spelling with a written
  reason, then correcting the interval 7 -> 14 with a written
  reason, must keep both corrections named old -> new with
  their reasons on the scaffold page and in the CSV
  correction_note; due becomes 2027-01-04 + 14 = 2027-01-18
  and status in service.
- Blank location and an interval correction with no reason are
  refused by name and store nothing.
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


class ScaffoldCorrectionHistoryWd2533Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2533",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2533",
                "site_id": "1",
                "location": "North elevatoin2533",
                "description": "Tube and coupler2533",
                "erected_date": "2027-01-04",
                "competent_person": "Omar2533",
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
                "competent_person": "Omar2533",
                "result": "pass",
                "findings": "Complete2533",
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
            "location": "North elevation2533",
            "reason": "spelling on the tag card2533",
            "actor": "Lead2533",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/scaffolds/{self.pk}", fields)
        return str(status), str(body)

    def test_every_correction_stays_named_page_and_csv(self) -> None:
        status, body = self.correct(location="")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("location is empty", body)
        self.assertEqual(self.row(), ("North elevatoin2533", 7))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("North elevation2533", 7))

        status, _h, body = self.c.post(
            f"/scaffolds/{self.pk}",
            {
                "form": "correct",
                "inspection_interval_days": "14",
                "reason": "",
                "actor": "Lead2533",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(str(status).startswith("200"), status)
        self.assertIn("reason is empty", str(body))
        self.assertEqual(self.row(), ("North elevation2533", 7))

        status, _h, _body = self.c.post(
            f"/scaffolds/{self.pk}",
            {
                "form": "correct",
                "inspection_interval_days": "14",
                "reason": "entered interval was weekly, signed plan is 14 days2533",
                "actor": "Lead2533",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(str(status).startswith("303"), status)
        self.assertEqual(self.row(), ("North elevation2533", 14))

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("North elevatoin2533", detail)
        self.assertIn("spelling on the tag card2533", detail)
        self.assertIn("inspection_interval_days 7 -&gt; 14", detail)
        self.assertIn("signed plan is 14 days2533", detail)
        self.assertIn("next inspection due 2027-01-18", detail)
        self.assertIn("Status: <b>in service</b>", detail)
        self.assertIn("Complete2533", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "North elevation2533")
        self.assertEqual(rows[0]["inspection_interval_days"], "14")
        self.assertEqual(rows[0]["next_inspection_due"], "2027-01-18")
        self.assertEqual(rows[0]["status"], "in service")
        self.assertIn("North elevatoin2533", rows[0]["correction_note"])
        self.assertIn("spelling on the tag card2533", rows[0]["correction_note"])
        self.assertIn("inspection_interval_days 7 -> 14", rows[0]["correction_note"])
        self.assertIn("signed plan is 14 days2533", rows[0]["correction_note"])


if __name__ == "__main__":
    unittest.main()
