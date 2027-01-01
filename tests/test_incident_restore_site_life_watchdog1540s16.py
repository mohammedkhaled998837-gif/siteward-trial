"""Restoring a withdrawn case dated after its site closed is refused.

Hand calculation first (today 2027-01-11): site Alpha1540S16 opened
2027-01-01. One recordable case dated 2027-01-09, then withdrawn
(withdrawn 1). Closing the site on 2027-01-08 stands because a
withdrawn case does not block closure (closed 2027-01-08). Restoring
the case would revive a live case dated one day after closure, the
state creating a case refuses, so restore is refused naming the site
and 2027-01-08 and withdrawn stays 1. Reopening the site removes the
block: restore then stands, withdrawn 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentRestoreSiteLifeWatchdog1540s16Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co1540S16",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla1540S16",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1540S16",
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
                        b"employment_type\nE1540S16,Worker1540S16,Carpenter,"
                        b"Alpha1540S16,2026-01-01,employee\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[:400]))
        status, headers, body = self.c.post(
            "/incidents/new",
            {
                "worker_employee_id": "E1540S16",
                "site_id": "1",
                "incident_date": "2027-01-09",
                "learned_date": "2027-01-09",
                "location": "Yard1540S16",
                "description": "Cut1540S16",
                "body_part": "arm",
                "object_substance": "tool",
                "case_type": "injury",
                "new_case": "1",
                "work_related": "1",
                "days_away": "0",
                "restriction_days": "0",
                "medical_beyond_first_aid": "1",
            },
        )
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

    def test_restore_after_site_closed_refused_then_reopen_stands(self) -> None:
        self.post_ok(f"{self.incident_url}/withdraw", {"reason": "entered twice"})
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(1,)])
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "finished"},
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-08",)])
        status, _h, body = self.c.post(f"{self.incident_url}/restore", {})
        self.assertFalse(status.startswith("303"), (status, body[:400]))
        self.assertIn("Alpha1540S16", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(1,)])
        self.post_ok("/sites/1/reopen", {"reason": "closure was wrong"})
        self.post_ok(f"{self.incident_url}/restore", {})
        self.assertEqual(self.sql("SELECT withdrawn FROM incidents"), [(0,)])


if __name__ == "__main__":
    unittest.main()
