"""Fall area or check dated outside its site's life refused (wd112000).

Hand calculation first (today 2027-01-11): Alpha112000 opened
2026-12-01 and closed 2027-01-08. FA-112000 opened 2027-01-07,
interval 30 days, ready check 2027-01-08 stands: live 1,
checks 1, next due 2027-02-07. A check dated 2027-01-09 is
after closure: refused naming Alpha112000 and 2027-01-08,
checks stay 1. A new area FA-112001 opened 2027-01-09 on
Alpha112000 is refused the same way, live stays 1.
Beta112000 opened 2027-01-05: an area opened 2027-01-04 is
refused naming Beta112000 and 2027-01-05. FA-112002 opened
2027-01-06 on Beta112000 stands (live 2) and its ready check
2027-01-09 stands (checks 2, next due 2027-02-08). Closing
Beta112000 at 2027-01-08 would strand that check, so closure
is refused naming the fall check and 2027-01-09 and
Beta112000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallSiteLifeWd112000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha112000", "2026-12-01"),
            ("Beta112000", "2027-01-05"),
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
        self.assertTrue(status.startswith(("200", "400")), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def area(self, area_id: str, site_id: str, opened: str) -> dict[str, str]:
        return {
            "area_id": area_id,
            "site_id": site_id,
            "location": f"Roof edge {area_id}",
            "protection_system": "guardrail system",
            "competent_person": "Mona112000",
            "check_interval_days": "30",
            "opened_date": opened,
            "notes": "",
        }

    def check_fields(self, check_id: str, checked: str) -> dict[str, str]:
        return {
            "check_id": check_id,
            "checked_date": checked,
            "checked_by": "Omar112000",
            "result": "ready",
            "findings": "",
        }

    def pk(self, area_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM fall_areas WHERE area_id='{area_id}'")[0][0]
        )

    def test_fall_area_and_check_outside_site_life_refused(self) -> None:
        self.post_ok("/fall-board", self.area("FA-112000", "1", "2027-01-07"))
        self.post_ok(
            f"/fall-board/{self.pk('FA-112000')}/check",
            self.check_fields("FC-112000-1", "2027-01-08"),
        )
        _s, _h, page = self.c.request("GET", "/fall-board")
        self.assertIn("2027-02-07", str(page))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished112000"},
        )
        self.refused(
            f"/fall-board/{self.pk('FA-112000')}/check",
            self.check_fields("FC-112000-2", "2027-01-09"),
            "Alpha112000",
            "2027-01-08",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fall_area_checks"), [(1,)])
        self.refused(
            "/fall-board",
            self.area("FA-112001", "1", "2027-01-09"),
            "Alpha112000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE withdrawn=0"), [(1,)]
        )
        self.refused(
            "/fall-board",
            self.area("FA-112003", "2", "2027-01-04"),
            "Beta112000",
            "2027-01-05",
        )
        self.post_ok("/fall-board", self.area("FA-112002", "2", "2027-01-06"))
        self.post_ok(
            f"/fall-board/{self.pk('FA-112002')}/check",
            self.check_fields("FC-112002-1", "2027-01-09"),
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE withdrawn=0"), [(2,)]
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fall_area_checks"), [(2,)])
        _s, _h, page = self.c.request("GET", "/fall-board")
        self.assertIn("2027-02-08", str(page))
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished112000"},
            "fall check",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
