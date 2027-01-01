"""Permit correction into an identical standing permit refused.

Hand calculation first (today 2027-01-11, site Alpha1210S18 opened
2026-12-01): PT-A1210S18 and PT-B1210S18 share type, site, company,
issuer, times, workers and controls; locations Bay 1 / Bay 2 1210S18:
open 2. Correcting PT-B's location to Bay 1 would leave two identical
open permits counted twice, as recording PT-B that way is refused:
refused naming PT-A1210S18, PT-B stays Bay 2, no correction note.
PT-C1210S18 shares all but issuer Issuerr1210S18 at Bay 1: correcting
its issuer to Issuer1210S18 is likewise refused, issuer stands.
Control: PT-B location to Bay 3 1210S18 stands; open permits 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitCorrectIdenticalWatchdog1210Site18Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha1210S18 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla1210S18",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S18",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel1210S18", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1210S18,Sara1210S18,Operator,Alpha1210S18,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, location, issuer in (
            ("PT-A1210S18", "Bay 1 1210S18", "Issuer1210S18"),
            ("PT-B1210S18", "Bay 2 1210S18", "Issuer1210S18"),
            ("PT-C1210S18", "Bay 1 1210S18", "Issuerr1210S18"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "lifting",
                    "site": "Alpha1210S18",
                    "location": location,
                    "company_id": "Steel1210S18",
                    "issued_by": issuer,
                    "starts_at": "2027-01-11T08:00",
                    "ends_at": "2027-01-11T16:00",
                    "workers": "E1210S18",
                    "controls": "lift director present",
                    "work_ended_at": "",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def pk(self, permit_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM permits WHERE permit_id='{permit_id}'")[0][0]
        )

    def test_correction_into_identical_standing_permit_refused(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(3,)]
        )
        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-B1210S18')}/correct-location",
            {"location": "Bay 1 1210S18", "reason": "bay misread1210S18"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("PT-A1210S18", body)
        self.assertEqual(
            self.sql(
                "SELECT location, correction_note FROM permits "
                "WHERE permit_id='PT-B1210S18'"
            ),
            [("Bay 2 1210S18", "")],
        )

        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-C1210S18')}/correct-issuer",
            {"issued_by": "Issuer1210S18", "reason": "issuer misspelled1210S18"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("PT-A1210S18", body)
        self.assertEqual(
            self.sql(
                "SELECT issued_by, correction_note FROM permits "
                "WHERE permit_id='PT-C1210S18'"
            ),
            [("Issuerr1210S18", "")],
        )

        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-B1210S18')}/correct-location",
            {"location": "Bay 3 1210S18", "reason": "bay misread1210S18"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT location FROM permits WHERE permit_id='PT-B1210S18'"),
            [("Bay 3 1210S18",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(3,)]
        )
