"""A withdrawn incident is not edited until restored (wd6800).

Hand calculation first (today 2027-02-10): one recordable case
2027-01-10 at Alpha6800, "Cut6800", arm, tool, injury, new, work
related, 0 days away, 0 restriction, medical beyond first aid:
1 recordable case counted once. Withdrawn with reason "entered
twice6800" it counts nowhere. Editing its description while
withdrawn must be refused by name naming the withdrawal reason;
description, withdrawn state and edited-audit lines (0) stand.
After restore the same edit passes once: "Cut on guard6800", one
edited audit line, recordable once; resubmitting is refused.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class IncidentWithdrawnEditWd6800Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha Co6800",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla6800",
                "safety_manager_since": "2027-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha6800",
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
                        b"employment_type\nE6800,Worker6800,Carpenter,"
                        b"Alpha6800,2026-01-01,employee\n"
                    ),
                )
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[:400]))
        self.case = {
            "worker_employee_id": "E6800",
            "site_id": "1",
            "incident_date": "2027-01-10",
            "learned_date": "2027-01-10",
            "location": "Yard6800",
            "description": "Cut6800",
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

    def test_withdrawn_edit_refused_restore_allows_it_once(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*), SUM(recordable) FROM incidents"), [(1, 1)]
        )
        self.post_ok(f"{self.incident_url}/withdraw", {"reason": "entered twice6800"})
        self.assertEqual(
            self.sql("SELECT withdrawn, description FROM incidents"),
            [(1, "Cut6800")],
        )

        status, _h, body = self.c.post(
            f"{self.incident_url}/edit",
            dict(self.case, description="Cut on guard6800"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("withdrawn", body)
        self.assertIn("entered twice6800", body)
        self.assertEqual(
            self.sql("SELECT withdrawn, description FROM incidents"),
            [(1, "Cut6800")],
        )
        self.assertEqual(self.edited_details(), [])

        self.post_ok(f"{self.incident_url}/restore", {})
        status, _h, _body = self.c.post(
            f"{self.incident_url}/edit",
            dict(self.case, description="Cut on guard6800"),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT withdrawn, description, recordable FROM incidents"),
            [(0, "Cut on guard6800", 1)],
        )
        details = self.edited_details()
        self.assertEqual(len(details), 1)
        self.assertIn("Cut6800 -> Cut on guard6800", details[0])

        status, _h, body = self.c.post(
            f"{self.incident_url}/edit",
            dict(self.case, description="Cut on guard6800"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("already stands", body)
        self.assertEqual(len(self.edited_details()), 1)


if __name__ == "__main__":
    unittest.main()
