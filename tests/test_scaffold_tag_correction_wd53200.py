"""Scaffold tag correction refuses a respelled standing tag.

Hand calculation first (today 2027-01-11):
- SC 53200 erected 2027-01-04, interval 7, North53200: live 1,
  due 2027-01-11.
- SC 53201 erected 2027-01-04, interval 7, South53200: live 2.
- Correcting SC 53201's tag to "sc  53200" (the standing tag
  respelled with a double space) must refuse naming SC 53200;
  tags stay SC 53200 / SC 53201, live 2.
- Correcting SC 53200's tag to its own respelling "SC  53200"
  must refuse as already its tag; no correction history.
- Correcting SC 53201 to a genuinely new tag SC 53202 stands:
  live 2, tags SC 53200 / SC 53202.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldTagCorrectionWd53200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Tag Site53200",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def add(self, tag_id: str, location: str) -> None:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": "1",
                "location": location,
                "description": "Tube and coupler53200",
                "erected_date": "2027-01-04",
                "competent_person": "Mona53200",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )

    def pk(self, tag_id: str) -> int:
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,))[0][0])

    def correct_tag(self, tag_id: str, new_tag: str) -> str:
        return self.post_ok(
            f"/scaffolds/{self.pk(tag_id)}",
            {
                "form": "correct_tag",
                "tag_id": new_tag,
                "reason": "tag-replaced53200",
                "actor": "Mona53200",
                "event_date": "2027-01-11",
            },
        )

    def tags(self) -> list[str]:
        return [str(r[0]) for r in self.sql("SELECT tag_id FROM scaffolds ORDER BY id")]

    def test_respelled_tag_correction_refused(self) -> None:
        self.add("SC 53200", "North53200")
        self.add("SC 53201", "South53200")
        self.assertEqual(self.tags(), ["SC 53200", "SC 53201"])

        body = self.correct_tag("SC 53201", "sc  53200")
        self.assertIn("SC 53200", body)
        self.assertIn("already recorded on another scaffold", body)
        self.assertEqual(self.tags(), ["SC 53200", "SC 53201"])

        body = self.correct_tag("SC 53200", "SC  53200")
        self.assertIn("already this scaffold", body)
        self.assertEqual(self.tags(), ["SC 53200", "SC 53201"])
        notes = self.sql("SELECT correction_note FROM scaffolds ORDER BY id")
        self.assertEqual([str(n[0] or "") for n in notes], ["", ""])

        self.correct_tag("SC 53201", "SC 53202")
        self.assertEqual(self.tags(), ["SC 53200", "SC 53202"])
