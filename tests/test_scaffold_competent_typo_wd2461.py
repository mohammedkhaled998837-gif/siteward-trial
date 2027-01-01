"""Scaffold register competent-person spelling corrected.

Hand calculation: today 2027-01-11, SC-2461 erected 2027-01-04,
interval 7 days, pass 2027-01-04, so due 2027-01-11 (due
today). Correcting register competent person Oamr2461 ->
Omar2461 moves only the spelling; due date, status and the
recorded inspection stand.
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


class ScaffoldCompetentTypoWd2461Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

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

    def test_competent_person_typo_corrected_due_stands(self) -> None:
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2461",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-2461",
                "site_id": "1",
                "location": "North elevation2461",
                "description": "Tube and coupler",
                "erected_date": "2027-01-04",
                "competent_person": "Oamr2461",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = int(conn.execute("SELECT id FROM scaffolds").fetchone()[0])
        conn.close()
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-04",
                "competent_person": "Omar2461",
                "result": "pass",
                "findings": "Complete2461",
            },
        )
        detail = self.get_ok(f"/scaffolds/{pk}")
        self.assertIn("Competent person: Oamr2461", detail)
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("SC-2461", self.get_ok("/"))

        for fields in (
            {"competent_person": "", "reason": "Badge spelling"},
            {"competent_person": "Oamr2461", "reason": "Badge spelling"},
            {"competent_person": "Omar2461", "reason": ""},
        ):
            _s, _h, resp = self.c.post(
                f"/scaffolds/{pk}",
                {
                    "form": "correct_competent",
                    "actor": "Dina2461",
                    "event_date": "2027-01-11",
                    **fields,
                },
            )
            self.assertIn("competent", resp.lower())
            self.assertIn("Competent person: Oamr2461", self.get_ok(f"/scaffolds/{pk}"))

        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "correct_competent",
                "competent_person": "Omar2461",
                "reason": "Badge spelling2461",
                "actor": "Dina2461",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/scaffolds/{pk}")
        self.assertIn("Competent person: Omar2461", detail)
        self.assertIn("Oamr2461 -&gt; Omar2461", detail)
        self.assertIn("Badge spelling2461", detail)
        self.assertIn("next inspection due 2027-01-11", detail)
        self.assertIn("pass</b> by Omar2461", detail)
        self.assertIn("SC-2461", self.get_ok("/"))

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffolds.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["competent_person"], "Omar2461")
        self.assertEqual(rows[0]["next_inspection_due"], "2027-01-11")

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Competent person: Omar2461", self.get_ok(f"/scaffolds/{pk}"))
