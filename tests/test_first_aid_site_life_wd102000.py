"""First-aid kit dated outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha102000 opened
2026-12-01 and closed 2027-01-08. FK-102000 placed 2027-01-07
stands (live 1) and its 2027-01-08 check stands (checks 1). A
check or a new kit dated 2027-01-09 is after closure: refused
naming Alpha102000 and 2027-01-08, counts stand. Beta102000
opened 2027-01-05: a kit placed 2027-01-04 is refused naming
the opening; FK-102002 placed 2027-01-07 with a 2027-01-09
check stands (live 2, checks 2). Closing Beta102000 at
2027-01-08 would strand that check, so closure is refused
naming the first-aid check and Beta102000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidSiteLifeWd102000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha102000", "2026-12-01"),
            ("Beta102000", "2027-01-05"),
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

    def kit(self, kit_id: str, site_id: str, placed: str) -> dict[str, str]:
        return {
            "kit_id": kit_id,
            "site_id": site_id,
            "location": "Gate cabin102000",
            "contents": "bandages102000",
            "responsible": "Dana102000",
            "placed_date": placed,
            "check_interval_days": "7",
            "notes": "",
        }

    def check(self, checked: str) -> dict[str, str]:
        return {
            "form": "check",
            "checked_date": checked,
            "checked_by": "Dana102000",
            "result": "complete",
            "missing_items": "",
            "notes": "",
        }

    def test_kit_and_check_outside_site_life_refused(self) -> None:
        self.post_ok("/first-aid", self.kit("FK-102000", "1", "2027-01-07"))
        self.post_ok("/first-aid/1", self.check("2027-01-08"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished102000"},
        )
        self.refused(
            "/first-aid/1", self.check("2027-01-09"), "Alpha102000", "2027-01-08"
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_checks"), [(1,)])
        self.refused(
            "/first-aid",
            self.kit("FK-102001", "1", "2027-01-09"),
            "Alpha102000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM first_aid_kits WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/first-aid",
            self.kit("FK-102003", "2", "2027-01-04"),
            "Beta102000",
            "2027-01-05",
        )
        self.post_ok("/first-aid", self.kit("FK-102002", "2", "2027-01-07"))
        self.post_ok("/first-aid/2", self.check("2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM first_aid_kits WHERE withdrawn=0"), [(2,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM first_aid_checks"), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished102000"},
            "first-aid check",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
