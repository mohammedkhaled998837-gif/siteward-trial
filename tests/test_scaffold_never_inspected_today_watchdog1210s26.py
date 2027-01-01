"""Scaffold never inspected stays named on Today.

Hand calculation first (today 2027-01-11, site Alpha1210S26):
- SC-1210S26 erected 2027-01-08, interval 7 days, next due
  2027-01-15, no inspection: named on Today never inspected.
  Pass inspection 2027-01-11 (next due 2027-01-18): leaves.
- SC2-1210S26 erected 2027-01-08, pass 2027-01-09, interval 7,
  due 2027-01-16: absent throughout.
- SC3-1210S26 erected 2027-01-08, never inspected, withdrawn:
  absent from Today.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class ScaffoldNeverInspectedTodayTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", dict(SITE_ANSWERS, name="Alpha1210S26"))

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

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        return str(body)

    def add(self, tag_id: str) -> int:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": "1",
                "location": f"Elevation {tag_id}",
                "description": "Tube and coupler1210S26",
                "erected_date": "2027-01-08",
                "competent_person": "Ana1210S26",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag_id,))[0][0])

    def inspect(self, pk: int, when: str) -> None:
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Ana1210S26",
                "result": "pass",
                "findings": "Complete1210S26",
            },
        )

    def test_never_inspected_named_until_first_pass(self) -> None:
        pk = self.add("SC-1210S26")
        pk2 = self.add("SC2-1210S26")
        self.inspect(pk2, "2027-01-09")
        pk3 = self.add("SC3-1210S26")
        self.post_ok(
            f"/scaffolds/{pk3}",
            {
                "form": "withdraw",
                "reason": "Dismantled1210S26",
                "actor": "Ana1210S26",
                "event_date": "2027-01-10",
            },
        )
        today = self.today()
        self.assertIn("SC-1210S26", today)
        self.assertIn("never inspected", today)
        self.assertIn("2027-01-08", today)
        self.assertNotIn("SC2-1210S26", today)
        self.assertNotIn("SC3-1210S26", today)

        self.inspect(pk, "2027-01-11")
        self.assertNotIn("SC-1210S26", self.today())
