"""Permit dated outside its site's life is refused by name.

Hand calculation first (today 2027-01-11): Alpha104000 opened
2026-12-01 and closed 2027-01-08. PT-104000 starting
2027-01-07 and ending 2027-01-08 stands (live 1); a permit starting 2027-01-09 after
closure is refused naming Alpha104000 and 2027-01-08, live
stays 1. Beta104000 opened 2027-01-05: a permit starting
2027-01-04 is before the site opened and is refused naming
Beta104000 and 2027-01-05, live stays 1. PT-104002 starting
2027-01-09 on Beta104000 stands (live 2). Closing Beta104000
at 2027-01-08 would strand that permit, so closure is refused
naming the permit and 2027-01-09 and Beta104000 stays open.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitSiteLifeWd104000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Permit104000 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla104000",
                "safety_manager_since": "2026-01-01",
            },
        )
        for name, opened in (
            ("Alpha104000", "2026-12-01"),
            ("Beta104000", "2027-01-05"),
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
        self.post_ok("/companies", {"name": "Steel104000", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E104000,Sara104000,Operator,Alpha104000,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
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

    def permit(
        self, permit_id: str, site: str, starts: str, ends: str = "2027-01-10"
    ) -> dict[str, str]:
        return {
            "permit_id": permit_id,
            "type": "lifting",
            "site": site,
            "location": "Bay104000",
            "company_id": "Steel104000",
            "issued_by": "Lead104000",
            "starts_at": f"{starts}T08:00",
            "ends_at": f"{ends}T16:00",
            "workers": "E104000",
            "controls": "lift director present",
            "work_ended_at": "",
        }

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM permits WHERE state IN ('issued','open','suspended')"
        )

    def test_permit_outside_site_life_refused(self) -> None:
        self.post_ok(
            "/permits",
            self.permit("PT-104000", "Alpha104000", "2027-01-07", "2027-01-08"),
        )
        self.assertEqual(self.live(), [(1,)])
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished104000"},
        )
        self.refused(
            "/permits",
            self.permit("PT-104001", "Alpha104000", "2027-01-09"),
            "Alpha104000",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(1,)])
        self.refused(
            "/permits",
            self.permit("PT-104003", "Beta104000", "2027-01-04"),
            "Beta104000",
            "2027-01-05",
        )
        self.assertEqual(self.live(), [(1,)])
        self.post_ok(
            "/permits",
            self.permit("PT-104002", "Beta104000", "2027-01-09", "2027-01-09"),
        )
        self.assertEqual(self.live(), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished104000"},
            "permit",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
