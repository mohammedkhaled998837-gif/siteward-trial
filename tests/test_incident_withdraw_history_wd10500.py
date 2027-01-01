"""Incident withdraw and restore stay named on the case screen (wd10500).

Hand calculation first (today 2027-01-11): one recordable case
2027-01-10 at Alpha10500, "Cut10500", 0 days away, 0 restriction:
recordable 1, withdrawn 0. Withdraw "entered twice10500" ->
withdrawn 1. Restore -> withdrawn 0 once, recordable 1 stands, and
the case screen still names both events with the withdraw reason
and date. Withdraw again "wrong worker10500" -> withdrawn 1,
standing reason named, all three events named in order; audit
withdrawn/restored events 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentWithdrawHistoryWd10500Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co10500",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla10500",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha10500",
                "is_establishment": "1",
                "opened_date": "2027-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={
                "file": (
                    "roster.csv",
                    (
                        b"employee_id,full_name,job_title,site,hire_date,"
                        b"employment_type\nE10500,Worker10500,Carpenter,"
                        b"Alpha10500,2026-01-01,employee\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[:400]))
        self.case = {
            "worker_employee_id": "E10500",
            "site_id": "1",
            "incident_date": "2027-01-10",
            "learned_date": "2027-01-10",
            "location": "Yard10500",
            "description": "Cut10500",
            "body_part": "arm",
            "object_substance": "tool",
            "case_type": "injury",
            "new_case": "1",
            "work_related": "1",
            "days_away": "0",
            "restriction_days": "0",
            "medical_beyond_first_aid": "1",
        }
        status, headers, body = self.c.post("/incidents/new", self.case)
        self.assertTrue(status.startswith("303"), (status, body[:400]))
        self.incident_url = headers["Location"]

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def detail(self) -> str:
        status, _h, body = self.c.request("GET", self.incident_url)
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_withdraw_restore_stay_named_on_case_screen(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*), SUM(recordable), SUM(withdrawn) FROM incidents"),
            [(1, 1, 0)],
        )
        self.post_ok(f"{self.incident_url}/withdraw", {"reason": "entered twice10500"})
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(1,)])
        self.assertIn("entered twice10500", self.detail())

        self.post_ok(f"{self.incident_url}/restore", {})
        self.assertEqual(
            self.sql("SELECT withdrawn, recordable FROM incidents"), [(0, 1)]
        )
        body = self.detail()
        self.assertIn("entered twice10500", body)
        self.assertIn("2027-01-11", body)
        self.assertLess(body.index("entered twice10500"), body.rindex("restored"))

        self.post_ok(f"{self.incident_url}/withdraw", {"reason": "wrong worker10500"})
        self.assertEqual(
            self.sql("SELECT withdrawn, withdraw_reason FROM incidents"),
            [(1, "wrong worker10500")],
        )
        body = self.detail()
        for text in ("entered twice10500", "restored", "wrong worker10500"):
            self.assertIn(text, body)
        self.assertLess(body.index("entered twice10500"), body.index("restored"))
        self.assertLess(body.rindex("restored"), body.rindex("wrong worker10500"))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM audit_log WHERE entity='incident' "
                "AND event IN ('withdrawn','restored')"
            ),
            [(3,)],
        )


if __name__ == "__main__":
    unittest.main()
