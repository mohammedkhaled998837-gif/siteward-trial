"""Heat reading dated outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha113000 opened
2026-12-01 and closed 2027-01-08. H-113000 measured
2027-01-07 11:00 stands (live 1). A reading measured
2027-01-09 11:00 is after closure: refused naming Alpha113000
and 2027-01-08, live stays 1. Beta113000 opened 2027-01-05: a
reading measured 2027-01-04 11:00 is refused naming the
opening; H-113002 measured 2027-01-09 11:00 stands (live 2).
Closing Beta113000 at 2027-01-08 would strand that reading, so
closure is refused naming the heat reading and 2027-01-09 and
Beta113000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HeatSiteLifeWd113000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha113000", "2026-12-01"),
            ("Beta113000", "2027-01-05"),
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

    def reading(self, reading_id: str, site_id: str, measured: str) -> dict[str, str]:
        return {
            "form": "reading",
            "reading_id": reading_id,
            "site_id": site_id,
            "area": "Deck113000",
            "measured_at": measured,
            "wbgt": "29.5",
            "unit": "C",
            "workload": "moderate113000",
            "clothing_adjustment": "0.5",
            "measured_by": "Dana113000",
            "notes": "",
        }

    def test_reading_outside_site_life_refused(self) -> None:
        self.post_ok("/heat", self.reading("H-113000", "1", "2027-01-07 11:00"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished113000"},
        )
        self.refused(
            "/heat",
            self.reading("H-113001", "1", "2027-01-09 11:00"),
            "Alpha113000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM heat_readings WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/heat",
            self.reading("H-113003", "2", "2027-01-04 11:00"),
            "Beta113000",
            "2027-01-05",
        )
        self.post_ok("/heat", self.reading("H-113002", "2", "2027-01-09 11:00"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM heat_readings WHERE withdrawn=0"), [(2,)]
        )
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished113000"},
            "heat reading",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
