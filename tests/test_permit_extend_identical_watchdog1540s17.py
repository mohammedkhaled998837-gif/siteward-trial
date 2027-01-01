"""Extending a permit into an identical standing permit refused.

Hand calculation first (today 2027-01-11, site Alpha1540S17 opened
2026-12-01): PT-A1540S17 and PT-B1540S17 share type, site, location,
company, issuer, start, workers and controls; only the end differs,
A 2027-01-11T16:00 and B 2027-01-12T16:00: open permits 2.
Extending A to 2027-01-12T16:00 would leave two identical open
permits counted twice, as recording A that way is refused: refused
naming PT-B1540S17, A's end stands, no extended event is recorded.
Control: extending A to 2027-01-12T17:00 stands, open permits 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitExtendIdenticalWatchdog1540S17Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Alpha1540S17 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla1540S17",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1540S17",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel1540S17", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1540S17,Sara1540S17,Operator,Alpha1540S17,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, ends_at in (
            ("PT-A1540S17", "2027-01-11T16:00"),
            ("PT-B1540S17", "2027-01-12T16:00"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "lifting",
                    "site": "Alpha1540S17",
                    "location": "Bay 1 1540S17",
                    "company_id": "Steel1540S17",
                    "issued_by": "Issuer1540S17",
                    "starts_at": "2027-01-11T08:00",
                    "ends_at": ends_at,
                    "workers": "E1540S17",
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

    def test_extension_into_identical_standing_permit_refused(self) -> None:
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(2,)]
        )
        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-A1540S17')}/extend",
            {"ends_at": "2027-01-12T16:00", "reason": "work continues1540S17"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("PT-B1540S17", body)
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE permit_id='PT-A1540S17'"),
            [("2027-01-11T16:00",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(0,)],
        )

        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-A1540S17')}/extend",
            {"ends_at": "2027-01-12T17:00", "reason": "work continues1540S17"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE permit_id='PT-A1540S17'"),
            [("2027-01-12T17:00",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permits WHERE state='open'"), [(2,)]
        )
