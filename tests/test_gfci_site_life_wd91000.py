"""GFCI item or test dated outside its site's life refused (wd91000).

Hand calculation first (today 2027-01-11): Alpha91000 opened
2026-12-01 and closed 2027-01-08. GF-91000 in service
2027-01-07, interval 1 month, pass test 2027-01-08 stands:
live 1, tests 1, next due 2027-02-08. A test dated 2027-01-09
is after closure: refused naming Alpha91000 and 2027-01-08,
tests stay 1. A new item GF-91001 in service 2027-01-09 on
Alpha91000 is refused the same way, live stays 1. Beta91000
opened 2027-01-05: an item in service 2027-01-04 is refused
naming Beta91000 and 2027-01-05. GF-91002 in service
2027-01-06 on Beta91000 stands (live 2) and its pass test
2027-01-09 stands (tests 2, due 2027-02-09). Closing
Beta91000 at 2027-01-08 would strand that test, so closure is
refused naming the GFCI test and 2027-01-09 and Beta91000
stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciSiteLifeWd91000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha91000", "2026-12-01"),
            ("Beta91000", "2027-01-05"),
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

    def item(self, item_id: str, site_id: str, in_service: str) -> dict[str, str]:
        return {
            "item_id": item_id,
            "site_id": site_id,
            "location": f"Gate cabin{item_id}",
            "description": f"GFCI receptacle{item_id}",
            "protection_kind": "gfci",
            "fixed_not_exposed": "no",
            "competent_person": "Mona91000",
            "in_service_date": in_service,
            "test_interval_months": "1",
            "notes": "",
        }

    def record_fields(self, tested: str) -> dict[str, str]:
        return {
            "form": "test",
            "tested_date": tested,
            "tested_by": "Mona91000",
            "test_kind": "gfci_trip",
            "trigger": "periodic",
            "result": "pass",
            "defect": "",
            "notes": "trip ok91000",
        }

    def pk(self, item_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM gfci_items WHERE item_id='{item_id}'")[0][0]
        )

    def test_gfci_item_and_test_outside_site_life_refused(self) -> None:
        self.post_ok("/gfci", self.item("GF-91000", "1", "2027-01-07"))
        self.post_ok(f"/gfci/{self.pk('GF-91000')}", self.record_fields("2027-01-08"))
        _s, _h, page = self.c.request("GET", "/gfci")
        self.assertIn("2027-02-08", str(page))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished91000"},
        )
        self.refused(
            f"/gfci/{self.pk('GF-91000')}",
            self.record_fields("2027-01-09"),
            "Alpha91000",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_tests"), [(1,)])
        self.refused(
            "/gfci",
            self.item("GF-91001", "1", "2027-01-09"),
            "Alpha91000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM gfci_items WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/gfci",
            self.item("GF-91003", "2", "2027-01-04"),
            "Beta91000",
            "2027-01-05",
        )
        self.post_ok("/gfci", self.item("GF-91002", "2", "2027-01-06"))
        self.post_ok(f"/gfci/{self.pk('GF-91002')}", self.record_fields("2027-01-09"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM gfci_items WHERE withdrawn=0"), [(2,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_tests"), [(2,)])
        _s, _h, page = self.c.request("GET", "/gfci")
        self.assertIn("2027-02-09", str(page))
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished91000"},
            "GFCI test",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
