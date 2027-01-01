"""Mistyped scaffold erected date corrected from its screen.

Hand calculation first (today 2027-01-11):
- Site opened 2026-12-01; SC-2021S5 erected typed 2027-01-09,
  really 2027-01-04, interval 7 days, never inspected, so next
  due 2027-01-16.
- Inspection 2027-01-08 is refused before the correction
  (before the erected date), standing inspections 0.
- Correcting erected 2027-01-09 -> 2027-01-04 names old -> new
  on the detail page and moves next due to 2027-01-11.
- The same inspection then stands; next due 2027-01-15.
- Blank, future 2027-01-12, before-opening 2026-11-30,
  after-standing-inspection 2027-01-09 and identical
  corrections are refused by name and store nothing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldErectedDateCorrectionMain2021Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2021S5",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2021S5",
                "site_id": "1",
                "location": "North elevation2021S5",
                "description": "Tube and coupler2021S5",
                "erected_date": "2027-01-09",
                "competent_person": "Omar2021S5",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        self.pk = int(conn.execute("SELECT id FROM scaffolds").fetchone()[0])
        conn.close()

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
            "SELECT erected_date, (SELECT COUNT(*) FROM scaffold_inspections "
            "WHERE withdrawn=0) FROM scaffolds"
        ).fetchone()
        conn.close()
        return found

    def inspect(self) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-08",
                "competent_person": "Omar2021S5",
                "result": "pass",
                "findings": "Complete2021S5",
            },
        )
        return str(status), str(body)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_erected",
            "erected_date": "2027-01-04",
            "reason": "erected date on the tag card2021S5",
            "actor": "Lead2021S5",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/scaffolds/{self.pk}", fields)
        return str(status), str(body)

    def test_erected_date_corrected_inspection_stands(self) -> None:
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-16", detail)
        self.assertIn("correct_erected", detail)

        status, body = self.inspect()
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("before the erected date 2027-01-09", body)
        self.assertEqual(self.row(), ("2027-01-09", 0))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("2027-01-04", 0))
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("Erected: 2027-01-04", detail)
        self.assertIn("erected_date 2027-01-09 -&gt; 2027-01-04", detail)
        self.assertIn("next inspection due 2027-01-11", detail)

        status, _body = self.inspect()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.row(), ("2027-01-04", 1))
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-15", detail)

        for over, needle in (
            ({"erected_date": ""}, "erected_date is empty"),
            ({"erected_date": "2027-01-12"}, "after today 2027-01-11"),
            ({"erected_date": "2026-11-30"}, "2026-12-01"),
            ({"erected_date": "2027-01-09"}, "inspection 2027-01-08"),
            ({"erected_date": "2027-01-04"}, "already stands"),
        ):
            status, body = self.correct(**over)
            self.assertTrue(status.startswith("200"), (over, status))
            self.assertIn(needle, body)
            self.assertEqual(self.row(), ("2027-01-04", 1))


if __name__ == "__main__":
    unittest.main()
