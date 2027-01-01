"""Scaffold tag CSV names correction history.

Hand calculation first (today 2027-01-11): SC-5400 erected
2027-01-04 at "North dekc5400", competent person "Mnoa5400",
interval 7 days entered. Pass inspection 2027-01-10, so the
next inspection is due 2027-01-17 and the tag is in service;
live tags 1. Correcting the location to "North deck5400" and
the competent person to "Mona5400", each with a written
reason, must leave the due date and status standing, and the
tag CSV row must name both corrections old -> new with their
reasons in a correction_note column, so the corrected words
do not read as first recorded.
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


class ScaffoldTagCsvHistoryWd5400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tag Site5400",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_tag_csv_names_location_and_competent_corrections(self) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": "SC-5400",
                "site_id": "1",
                "location": "North dekc5400",
                "description": "Tube and coupler5400",
                "erected_date": "2027-01-04",
                "competent_person": "Mnoa5400",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        pk = int(self.sql("SELECT id FROM scaffolds WHERE tag_id='SC-5400'")[0][0])
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "inspect",
                "inspected_date": "2027-01-10",
                "competent_person": "Mnoa5400",
                "result": "pass",
                "findings": "Complete5400",
            },
        )
        board = self.get_ok("/scaffold-tags")
        self.assertIn("Live tags: 1", board)
        self.assertIn("in service: 1", board)
        self.assertIn("2027-01-17", board)

        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "correct_location",
                "location": "North deck5400",
                "reason": "Deck5400 spelling read from the tag",
                "actor": "Lead5400",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "correct_competent",
                "competent_person": "Mona5400",
                "reason": "Name5400 spelling read from the card",
                "actor": "Lead5400",
                "event_date": "2027-01-11",
            },
        )

        rows = list(csv.DictReader(io.StringIO(self.get_ok("/scaffold-tags.csv"))))
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["tag_id"], "SC-5400")
        self.assertEqual(row["location"], "North deck5400")
        self.assertEqual(row["competent_person"], "Mona5400")
        self.assertEqual(row["status"], "in service")
        self.assertEqual(row["next_inspection_due"], "2027-01-17")
        self.assertIn("correction_note", row)
        self.assertIn("North dekc5400", row["correction_note"])
        self.assertIn("North deck5400", row["correction_note"])
        self.assertIn("Deck5400 spelling", row["correction_note"])
        self.assertIn("Mnoa5400", row["correction_note"])
        self.assertIn("Mona5400", row["correction_note"])
        self.assertIn("Name5400 spelling", row["correction_note"])


if __name__ == "__main__":
    unittest.main()
