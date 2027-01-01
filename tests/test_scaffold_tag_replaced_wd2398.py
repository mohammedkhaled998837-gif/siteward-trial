"""Scaffold tag replaced after loss; history and due carry exact.

Hand first (today 2027-01-11): SC-2398 erected 2027-01-01,
interval 7, pass 2027-01-04 -> due 2027-01-11, due today.
Tag lost and replaced SC-2398 -> SC-2398B: same scaffold,
pass 2027-01-04 and due 2027-01-11 unchanged, old tag named.
SC2-2398 pass 2027-01-11 -> due 2027-01-18, unchanged.
Pass SC-2398B 2027-01-11 -> due 2027-01-18, 2 inspections.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldTagReplacedWd2398Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2398",
                "street_address": "9 Dock Rd",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, tag: str, erected: str) -> int:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag,
                "site_id": "1",
                "location": "North elevation2398",
                "description": "Tube and coupler2398",
                "erected_date": erected,
                "competent_person": "Omar2398",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        return int(self.sql("SELECT id FROM scaffolds WHERE tag_id=?", (tag,))[0][0])

    def inspect(self, pk: int, when: str) -> None:
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "inspect",
                "inspected_date": when,
                "competent_person": "Omar2398",
                "result": "pass",
                "findings": "Complete2398",
            },
        )

    def test_tag_replaced_history_and_due_carry(self) -> None:
        pk = self.add("SC-2398", "2027-01-01")
        pk2 = self.add("SC2-2398", "2027-01-04")
        self.inspect(pk, "2027-01-04")
        self.inspect(pk2, "2027-01-11")
        body = self.get_ok("/scaffolds")
        self.assertIn("SC-2398", body)
        self.assertIn("due today", body)
        # Physical tag lost: replace it from the screen.
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "correct_tag",
                "tag_id": "SC-2398B",
                "reason": "Tag lost2398, replacement fitted",
                "actor": "Omar2398",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/scaffolds/{pk}")
        self.assertIn("SC-2398B", detail)
        self.assertIn("SC-2398 -&gt; SC-2398B", detail)
        self.assertIn("Tag lost2398", detail)
        self.assertIn("2027-01-04", detail)  # inspection history kept
        self.assertIn("2027-01-11", detail)  # due unchanged
        body = self.get_ok("/scaffolds")
        self.assertIn("SC-2398B", body)
        self.assertIn("SC2-2398", body)
        self.assertIn("2027-01-18", body)  # SC2 due unchanged
        csv_body = self.get_ok("/scaffolds.csv")
        self.assertIn("SC-2398B", csv_body)
        self.assertIn("2027-01-11", csv_body)
        # Duplicate replacement tag refused by name, nothing stored.
        _status, _h, refusal = self.c.post(
            f"/scaffolds/{pk}",
            {
                "form": "correct_tag",
                "tag_id": "sc2-2398",
                "reason": "Again2398",
                "actor": "Omar2398",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("already recorded", refusal)
        self.assertEqual(
            self.sql("SELECT tag_id FROM scaffolds WHERE id=?", (pk,))[0][0],
            "SC-2398B",
        )
        # Next pass under the new tag: due 2027-01-18, history 2.
        self.inspect(pk, "2027-01-11")
        detail = self.get_ok(f"/scaffolds/{pk}")
        self.assertIn("2027-01-18", detail)
        self.assertEqual(
            self.sql(
                "SELECT count(*) FROM scaffold_inspections WHERE scaffold_pk=?",
                (pk,),
            )[0][0],
            2,
        )
