"""Scaffold dated outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha100000 opened
2026-12-01 and closed 2027-01-08. SC-100000 erected 2027-01-07
stands (live 1) and its 2027-01-08 inspection stands
(inspections 1). An inspection or a new scaffold dated
2027-01-09 is after closure: refused naming Alpha100000 and
2027-01-08, counts stand. Beta100000 opened 2027-01-05: a
scaffold erected 2027-01-04 is refused naming the opening;
SC-100002 erected 2027-01-07 with a 2027-01-09 inspection
stands (live 2, inspections 2). Closing Beta100000 at
2027-01-08 would strand that inspection, so closure is refused
naming the scaffold inspection and Beta100000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ScaffoldSiteLifeWd100000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha100000", "2026-12-01"),
            ("Beta100000", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def scaffold(self, tag_id: str, site_id: str, erected: str) -> dict[str, str]:
        return {
            "tag_id": tag_id,
            "site_id": site_id,
            "location": "North face100000",
            "description": "tube and fitting100000",
            "erected_date": erected,
            "competent_person": "Dana100000",
            "inspection_interval_days": "7",
            "notes": "",
        }

    def inspect(self, inspected: str) -> dict[str, str]:
        return {
            "form": "inspect",
            "inspected_date": inspected,
            "competent_person": "Dana100000",
            "result": "pass",
            "findings": "",
        }

    def test_scaffold_and_inspection_outside_site_life_refused(self) -> None:
        self.post_ok("/scaffolds", self.scaffold("SC-100000", "1", "2027-01-07"))
        self.post_ok("/scaffolds/1", self.inspect("2027-01-08"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished100000"},
        )
        self.refused(
            "/scaffolds/1", self.inspect("2027-01-09"), "Alpha100000", "2027-01-08"
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM scaffold_inspections"), [(1,)])
        self.refused(
            "/scaffolds",
            self.scaffold("SC-100001", "1", "2027-01-09"),
            "Alpha100000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM scaffolds WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/scaffolds",
            self.scaffold("SC-100003", "2", "2027-01-04"),
            "Beta100000",
            "2027-01-05",
        )
        self.post_ok("/scaffolds", self.scaffold("SC-100002", "2", "2027-01-07"))
        self.post_ok("/scaffolds/2", self.inspect("2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM scaffolds WHERE withdrawn=0"), [(2,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM scaffold_inspections"), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished100000"},
            "scaffold inspection",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
