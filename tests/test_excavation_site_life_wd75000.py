"""Excavation dated outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha75000 opened
2026-12-01 and closed 2027-01-08. EX-75000 opened 2027-01-07
stands (live 1) and its 2027-01-08 inspection stands
(inspections 1). An inspection or a new excavation dated
2027-01-09 is after closure: refused naming Alpha75000 and
2027-01-08, counts stand. Beta75000 opened 2027-01-05: an
excavation opened 2027-01-04 is refused naming the opening;
EX-75002 opened 2027-01-09 stands (live 2). Closing Beta75000
at 2027-01-08 would strand EX-75002, so closure is refused
naming the excavation and Beta75000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ExcavationSiteLifeWd75000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha75000", "2026-12-01"),
            ("Beta75000", "2027-01-05"),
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

    def excavation(
        self, excavation_id: str, site_id: str, opened: str
    ) -> dict[str, str]:
        return {
            "excavation_id": excavation_id,
            "site_id": site_id,
            "location": "North trench75000",
            "depth_feet": "6.5",
            "protective_system": "shoring",
            "system_detail": "hydraulic shores",
            "opened_date": opened,
            "notes": "",
        }

    def test_excavation_and_inspection_outside_site_life_refused(self) -> None:
        self.post_ok("/excavations", self.excavation("EX-75000", "1", "2027-01-07"))
        self.post_ok(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-08",
                "competent_person": "Dana75000",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished75000"},
        )
        self.refused(
            "/excavations/1",
            {
                "form": "inspect",
                "inspected_date": "2027-01-09",
                "competent_person": "Dana75000",
                "result": "safe_to_enter",
                "findings": "",
                "precautions": "",
                "notes": "",
            },
            "Alpha75000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavation_inspections"), [(1,)]
        )
        self.refused(
            "/excavations",
            self.excavation("EX-75001", "1", "2027-01-09"),
            "Alpha75000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavations WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/excavations",
            self.excavation("EX-75003", "2", "2027-01-04"),
            "Beta75000",
            "2027-01-05",
        )
        self.post_ok("/excavations", self.excavation("EX-75002", "2", "2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM excavations WHERE withdrawn=0"), [(2,)]
        )
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished75000"},
            "excavation",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
