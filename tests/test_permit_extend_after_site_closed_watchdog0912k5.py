"""Permit extended past its site's closure (watchdog0912k5).

Hand calculation first (today 2027-01-11): Alpha0912K5 opened
2026-12-01. PT-0912K5 lifting starts 2027-01-10T08:00, ends
2027-01-11T16:00: open 1, ending today. The site
closes 2027-01-12, after the permit end. Extending to
2027-01-13T16:00 (1 day after closure) is refused naming
Alpha0912K5, 2027-01-12 and 2027-01-13; ends_at stays
2027-01-11T16:00 and no extended event is recorded. Extending to
2027-01-12T16:00, the closure day itself, stands: ends_at
2027-01-12T16:00, still open 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitExtendAfterSiteClosedWatchdog0912k5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Extend0912K5 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla0912K5",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0912K5",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel0912K5", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E0912K5,Sara0912K5,Operator,Alpha0912K5,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-0912K5",
                "type": "lifting",
                "site": "Alpha0912K5",
                "location": "Bay 0912K5",
                "company_id": "Steel0912K5",
                "issued_by": "Lead0912K5",
                "starts_at": "2027-01-10T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E0912K5",
                "controls": "lift director present",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-12", "closure_reason": "work finished0912k5"},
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def extend(self, ends_at: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/permits/1/extend",
            {"ends_at": ends_at, "reason": "issuer extended0912k5"},
        )
        return str(status), str(body)

    def test_extend_past_closure_refused_closure_day_stands(self) -> None:
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-12",)],
        )
        status, body = self.extend("2027-01-13T16:00")
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("Alpha0912K5", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-13", body)
        self.assertEqual(
            self.sql("SELECT ends_at, state FROM permits WHERE id=1"),
            [("2027-01-11T16:00", "open")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(0,)],
        )
        status, body = self.extend("2027-01-12T16:00")
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT ends_at, state FROM permits WHERE id=1"),
            [("2027-01-12T16:00", "open")],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
