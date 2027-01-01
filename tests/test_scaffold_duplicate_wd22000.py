"""Identical live scaffold under a new tag refused.

Hand calculation first (today 2027-01-11):
- SC-22000 site 1, North bay22000, tube scaffold22000,
  erected 2027-01-04, competent Mona22000, interval 7,
  notes morning22000: live 1, never inspected 1,
  due 2027-01-11.
- Resubmitting SC-22000B identical (location respelled,
  interval 07) is refused naming SC-22000; live stays 1.
- Different location South bay22000 SC-22000D: live 2.
  Correcting its location to North bay22000 is refused
  naming SC-22000; live stays 2.
- Withdraw SC-22000, re-record identical SC-22000C:
  live 2, withdrawn 1. Restoring SC-22000 is refused
  naming SC-22000C; live stays 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldDuplicateWd22000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard22000",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "tag_id": "SC-22000",
            "site_id": "1",
            "location": "North bay22000",
            "description": "tube scaffold22000",
            "erected_date": "2027-01-04",
            "competent_person": "Mona22000",
            "inspection_interval_days": "7",
            "notes": "morning22000",
        }
        fields.update(over)
        status, _h, body = self.c.post("/scaffolds", fields)
        return str(status), str(body)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def counts(self) -> tuple[int, int]:
        live = int(self.sql("SELECT COUNT(*) FROM scaffolds WHERE withdrawn=0")[0][0])
        withdrawn = int(
            self.sql("SELECT COUNT(*) FROM scaffolds WHERE withdrawn=1")[0][0]
        )
        return live, withdrawn

    def pk(self, tag: str) -> int:
        return int(self.sql(f"SELECT id FROM scaffolds WHERE tag_id='{tag}'")[0][0])

    def act(self, tag: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(f"/scaffolds/{self.pk(tag)}", fields)
        return str(status), str(body)

    def test_identical_live_scaffold_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 0))

        status, body = self.create(
            tag_id="SC-22000B",
            location=" north  BAY22000 ",
            inspection_interval_days="07",
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("SC-22000", body)
        self.assertEqual(self.counts(), (1, 0))

        status, _body = self.create(tag_id="SC-22000D", location="South bay22000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 0))

        status, body = self.act(
            "SC-22000D",
            {
                "form": "correct_location",
                "location": "North bay22000",
                "reason": "tag card22000",
                "actor": "Lead22000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("SC-22000", body)
        self.assertEqual(self.counts(), (2, 0))
        self.assertEqual(
            self.sql("SELECT location FROM scaffolds WHERE tag_id='SC-22000D'"),
            [("South bay22000",)],
        )

        status, _body = self.act(
            "SC-22000",
            {
                "form": "withdraw",
                "reason": "entered twice22000",
                "actor": "Mona22000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 1))

        status, _body = self.create(tag_id="SC-22000C")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (2, 1))

        status, body = self.act(
            "SC-22000",
            {
                "form": "restore",
                "reason": "sheet confirmed22000",
                "actor": "Omar22000",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("SC-22000C", body)
        self.assertEqual(self.counts(), (2, 1))


if __name__ == "__main__":
    unittest.main()
