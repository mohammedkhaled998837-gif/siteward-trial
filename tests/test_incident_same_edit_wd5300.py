"""Incident edit with recorded values refused (wd5300).

Hand expectation, written before running. Today 2027-02-10.
One recordable case 2027-01-10 at Alpha5300, "Cut5300", arm,
tool, injury, new, work related, 0 days away, 0 restriction,
medical beyond first aid: 1 recordable case counted once.
Submitting the edit form with every recorded value unchanged
must be refused by name and write no edited audit history.
A real description edit writes exactly one edited audit line
naming old -> new; resubmitting it is refused, count stays
one, case stays recordable once.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentSameEditWd5300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co5300",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla5300",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha5300",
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
                        b"employment_type\nE5300,Worker5300,Carpenter,"
                        b"Alpha5300,2026-01-01,employee\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[:400]))
        self.case = {
            "worker_employee_id": "E5300",
            "site_id": "1",
            "incident_date": "2027-01-10",
            "learned_date": "2027-01-10",
            "location": "Yard5300",
            "description": "Cut5300",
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

    def edited_details(self) -> list[str]:
        return [
            str(r[0])
            for r in self.sql(
                "SELECT detail FROM audit_log WHERE entity='incident' "
                "AND event='edited' ORDER BY id"
            )
        ]

    def test_same_values_refused_history_stands(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*), SUM(recordable) FROM incidents"), [(1, 1)]
        )

        status, _h, body = self.c.post(f"{self.incident_url}/edit", dict(self.case))
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        self.assertEqual(self.edited_details(), [])
        self.assertEqual(
            self.sql("SELECT COUNT(*), SUM(recordable) FROM incidents"), [(1, 1)]
        )

        status, _h, _body = self.c.post(
            f"{self.incident_url}/edit",
            dict(self.case, description="Cut on guard5300"),
        )
        self.assertTrue(status.startswith("303"), status)
        details = self.edited_details()
        self.assertEqual(len(details), 1)
        self.assertIn("Cut5300 -> Cut on guard5300", details[0])

        status, _h, body = self.c.post(
            f"{self.incident_url}/edit",
            dict(self.case, description="Cut on guard5300"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        self.assertEqual(len(self.edited_details()), 1)
        self.assertEqual(
            self.sql("SELECT COUNT(*), SUM(recordable) FROM incidents"), [(1, 1)]
        )

        status, _h, body = self.c.request("GET", self.incident_url)
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Cut on guard5300", body)


if __name__ == "__main__":
    unittest.main()
