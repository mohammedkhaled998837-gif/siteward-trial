"""Scaffold happened dates typed tomorrow are refused (real-day).

Hand expectation, today 2027-01-11: erecting and inspecting are
things that happened, so erected_date or inspected_date typed one
day late (2027-01-12, the usual typo) is refused naming the date
and today, and nothing is stored. A future inspection would also
push the next due date out and hide an overdue scaffold. Dates
today record normally.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldFutureDatesReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.post(
            "/sites",
            {
                "name": "S",
                "street_address": "1 Rd",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def add(self, erected_date: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/scaffolds",
            {
                "tag_id": "SC-1",
                "site_id": "1",
                "location": "North elevation",
                "description": "Tube and coupler",
                "erected_date": erected_date,
                "competent_person": "Dana",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        return status, str(body)

    def test_tomorrow_erected_and_inspected_refused(self) -> None:
        _status, body = self.add("2027-01-12")
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM scaffolds"), [(0,)])

        status, _body = self.add("2027-01-04")
        self.assertTrue(status.startswith("303"), status)
        pk = self.sql("SELECT id FROM scaffolds")[0][0]

        _status, _h, body = self.c.post(
            f"/scaffolds/{pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-12",
                "competent_person": "Dana",
                "result": "pass",
                "findings": "Complete",
            },
        )
        self.assertIn("2027-01-12", str(body))
        self.assertIn("2027-01-11", str(body))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM scaffold_inspections"), [(0,)])

        status, _h, _b = self.c.post(
            f"/scaffolds/{pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-11",
                "competent_person": "Dana",
                "result": "pass",
                "findings": "Complete",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT inspected_date FROM scaffold_inspections"),
            [("2027-01-11",)],
        )
