"""First-aid kit responsible-person spelling corrected.

Hand calculation: today 2027-01-11, kit FA-2467 placed
2027-01-04, interval 7 days, complete check 2027-01-04, so
next check due 2027-01-11 (due today). Correcting the
responsible person Oamr2467 -> Omar2467 moves only the
spelling; due date, status and the recorded check stand.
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


class FirstAidResponsibleTypoWd2467Tests(unittest.TestCase):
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

    def test_responsible_typo_corrected_due_stands(self) -> None:
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2467",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/first-aid",
            {
                "kit_id": "FA-2467",
                "site_id": "1",
                "location": "Gate cabin2467",
                "contents": "Bandages2467",
                "responsible": "Oamr2467",
                "placed_date": "2027-01-04",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = int(conn.execute("SELECT id FROM first_aid_kits").fetchone()[0])
        conn.close()
        self.post_ok(
            f"/first-aid/{pk}",
            {
                "form": "check",
                "checked_date": "2027-01-04",
                "checked_by": "Omar2467",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        detail = self.get_ok(f"/first-aid/{pk}")
        self.assertIn("Responsible: Oamr2467", detail)
        self.assertIn("next check due 2027-01-11", detail)
        self.assertIn("FA-2467", self.get_ok("/"))

        base = {
            "form": "correct",
            "location": "Gate cabin2467",
            "contents": "Bandages2467",
            "check_interval_days": "7",
            "actor": "Dina2467",
            "event_date": "2027-01-11",
        }
        for fields, named in (
            ({"responsible": "", "reason": "Badge spelling"}, "responsible"),
            ({"responsible": "Omar2467", "reason": ""}, "reason"),
        ):
            _s, _h, resp = self.c.post(f"/first-aid/{pk}", {**base, **fields})
            self.assertIn(named, resp.lower())
            self.assertIn("Responsible: Oamr2467", self.get_ok(f"/first-aid/{pk}"))

        self.post_ok(
            f"/first-aid/{pk}",
            {**base, "responsible": "Omar2467", "reason": "Badge spelling2467"},
        )
        detail = self.get_ok(f"/first-aid/{pk}")
        self.assertIn("Responsible: Omar2467", detail)
        self.assertIn("Oamr2467 -&gt; Omar2467", detail)
        self.assertIn("Badge spelling2467", detail)
        self.assertIn("next check due 2027-01-11", detail)
        self.assertIn("2027-01-04 by Omar2467", detail)
        self.assertIn("FA-2467", self.get_ok("/"))

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/first-aid.csv"))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["responsible"], "Omar2467")
        self.assertEqual(rows[0]["next_due"], "2027-01-11")

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Responsible: Omar2467", self.get_ok(f"/first-aid/{pk}"))
