"""Scaffold restored outside site life (watchdog0816-site-d3).

Hand calculation first (today 2027-01-11): Alpha0816D3 opened
2026-12-01, scaffold SC-A0816D3 at North bay0816d3, tube
scaffold0816d3, erected 2027-01-09, competent Mona0816D3,
interval 7 days, next due 2027-01-16; live scaffolds at
Alpha0816D3 = 1. Withdrawn (entered twice0816d3, Dana0816D3,
2027-01-10), then Alpha0816D3 closes 2027-01-08 (a withdrawn
scaffold does not block closure); live = 0. Restoring it is
refused naming Alpha0816D3 and 2027-01-08; it stays withdrawn,
live stays 0. Control: Beta0816D3 opened 2026-12-01,
SC-B0816D3 same location/description/person/interval erected
2027-01-07, next due 2027-01-14; withdrawn, Beta0816D3 closes
2027-01-08, restore stands (inside site life): live scaffolds
at Beta0816D3 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldRestoreSiteLifeWatchdog0816d3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0816D3", "Beta0816D3"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def scaffold(self, tag_id: str, site_id: str, erected: str) -> int:
        self.post_ok(
            "/scaffolds",
            {
                "tag_id": tag_id,
                "site_id": site_id,
                "location": "North bay0816d3",
                "description": "tube scaffold0816d3",
                "erected_date": erected,
                "competent_person": "Mona0816D3",
                "inspection_interval_days": "7",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM scaffolds WHERE tag_id='" + tag_id + "'")[0][0]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0816d3",
                "actor": "Dana0816D3",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0816d3"},
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.scaffold("SC-A0816D3", "1", "2027-01-09")
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM scaffolds WHERE site_id=1 AND withdrawn=0"),
            [(1,)],
        )
        self.withdraw(pk)
        self.close(1)
        status, _h, body = self.c.post(
            f"/scaffolds/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816d3",
                "actor": "Dana0816D3",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0816D3", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM scaffolds WHERE site_id=1 AND withdrawn=0"),
            [(0,)],
        )

        pk = self.scaffold("SC-B0816D3", "2", "2027-01-07")
        self.withdraw(pk)
        self.close(2)
        self.post_ok(
            f"/scaffolds/{pk}",
            {
                "form": "restore",
                "reason": "record confirmed0816d3",
                "actor": "Dana0816D3",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM scaffolds WHERE site_id=2 AND withdrawn=0"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
