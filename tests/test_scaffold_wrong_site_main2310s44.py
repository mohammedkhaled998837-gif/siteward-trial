"""Scaffold recorded at the wrong site corrected from its screen.

Hand calculation first (today 2027-01-11):
- Alpha2310S44 (site 1, wrong pick) and Beta2310S44 (site 2,
  real site) opened 2026-12-01; Delta2310S44 (site 3) opened
  2027-01-07.
- SC-2310S44A recorded on Alpha, erected 2027-01-04, interval
  7 days, pass inspection 2027-01-04, so next due 2027-01-11:
  due today.
- Blank, unknown (999), Delta (opened after the scaffold was
  erected and inspected), unchanged Alpha and no-reason
  corrections are refused by name and store nothing.
- SC-2310S44B identical in every guarded field at Beta:
  correcting A onto Beta is refused naming B. Withdraw B, then
  correcting A to Beta keeps due 2027-01-11, due-today status
  and the inspection standing, names old -> new site with the
  reason, and the CSV carries Beta2310S44.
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


class ScaffoldWrongSiteMain2310S44Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha2310S44", "2026-12-01"),
            ("Beta2310S44", "2026-12-01"),
            ("Delta2310S44", "2027-01-07"),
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
        self.pk = self.record("SC-2310S44A", "1")
        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Omar2310S44",
                "result": "pass",
                "findings": "Complete2310S44",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def record(self, tag: str, site_id: str) -> int:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag,
                "site_id": site_id,
                "location": "North2310S44",
                "description": "Loading platform2310S44",
                "erected_date": "2027-01-04",
                "competent_person": "Omar2310S44",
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

    def sites(self) -> Any:
        conn = sqlite3.connect(self.db)
        found = conn.execute(
            "SELECT tag_id, site_id FROM scaffolds ORDER BY id"
        ).fetchall()
        conn.close()
        return found

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_site",
            "site_id": "2",
            "reason": "wrong site picked2310S44",
            "actor": "Lead2310S44",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/scaffolds/{self.pk}", fields)
        return str(status), str(body)

    def test_wrong_site_corrected_due_stands(self) -> None:
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("correct_site", detail)
        self.assertIn("Site: Alpha2310S44", detail)

        for over, needle in (
            ({"site_id": ""}, "site_id is empty"),
            ({"site_id": "999"}, "not a recorded site"),
            ({"site_id": "3"}, "Delta2310S44"),
            ({"site_id": "1"}, "unchanged"),
            ({"reason": ""}, "reason is empty"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
        self.assertEqual(self.sites(), [("SC-2310S44A", 1)])

        other = self.record("SC-2310S44B", "2")
        status, body = self.correct()
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("SC-2310S44B", body)
        self.assertEqual(self.sites(), [("SC-2310S44A", 1), ("SC-2310S44B", 2)])

        self.post_ok(
            f"/scaffolds/{other}",
            {
                "form": "withdraw",
                "reason": "duplicate entry2310S44",
                "actor": "Lead2310S44",
                "event_date": "2027-01-11",
            },
        )
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.sites(), [("SC-2310S44A", 2), ("SC-2310S44B", 2)])

        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("Site: Beta2310S44", detail)
        self.assertIn("Alpha2310S44 -&gt; Beta2310S44", detail)
        self.assertIn("wrong site picked2310S44", detail)
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("Status: <b>due today</b>", detail)
        self.assertIn("Complete2310S44", detail)

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["site"], "Beta2310S44")
        self.assertEqual(rows[0]["next_inspection_due"], "2027-01-11")
        self.assertEqual(rows[0]["status"], "due today")
        self.assertIn("Alpha2310S44 -> Beta2310S44", rows[0]["correction_note"])


if __name__ == "__main__":
    unittest.main()
