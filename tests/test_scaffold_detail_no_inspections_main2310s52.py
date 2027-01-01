"""Scaffold detail opens before its first inspection.

Hand calculation first (today 2027-01-11):
- Site opened 2026-12-01; SC-2310S52 erected 2027-01-04,
  interval 7 days, no inspections, so next due 2027-01-11.
- The detail page opens, says none recorded yet, and its
  Record-inspection form carries one blank inspected_date input.
- After a pass inspection on 2027-01-04 the next due stays
  2027-01-11 and the form still carries one blank input, not
  the standing inspection's date prefilled.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldDetailNoInspectionsMain2310S52Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S52",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2310S52",
                "site_id": "1",
                "location": "North elevation2310S52",
                "description": "Tube and coupler2310S52",
                "erected_date": "2027-01-04",
                "competent_person": "Omar2310S52",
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

    def test_detail_opens_with_no_inspections(self) -> None:
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("None recorded yet.", detail)
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertEqual(detail.count("name='inspected_date'"), 1)
        self.assertIn("<input name='inspected_date'>", detail)

        self.post_ok(
            f"/scaffolds/{self.pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Omar2310S52",
                "result": "pass",
                "findings": "Complete2310S52",
            },
        )
        detail = self.get_ok(f"/scaffolds/{self.pk}")
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertEqual(detail.count("name='inspected_date'"), 1)
        self.assertIn("<input name='inspected_date'>", detail)
        self.assertNotIn("name='inspected_date' value=", detail)
