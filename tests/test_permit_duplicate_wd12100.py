"""Identical open permit under a new id is refused.

Hand calculation first (today 2027-01-11):
- PT-12100 lifting at Alpha Yard12100, Bay 12100, Steel12100,
  issued by Lead12100, 2027-01-11T08:00 to 2027-01-11T16:00,
  workers E12100A, controls "lift director present12100":
  open permits 1, ending today 1.
- The identical permit resubmitted as PT-12100B must be refused
  naming PT-12100; open stays 1.
- Importing the identical standing permit as PT-12100D imports 0
  and is refused naming PT-12100.
- A different permit (Bay 12101) stands: open 2.
- After PT-12100 is cancelled, the identical content recorded as
  PT-12100C stands (cancelled does not block): open 2, cancelled 1.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitDuplicateWd12100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Duplicate12100 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla12100",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard12100",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel12100", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E12100A,Sara12100,Operator,Alpha Yard12100,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def fields(self, **over: str) -> dict[str, str]:
        values = {
            "permit_id": "PT-12100",
            "type": "lifting",
            "site": "Alpha Yard12100",
            "location": "Bay 12100",
            "company_id": "Steel12100",
            "issued_by": "Lead12100",
            "starts_at": "2027-01-11T08:00",
            "ends_at": "2027-01-11T16:00",
            "workers": "E12100A",
            "controls": "lift director present12100",
            "work_ended_at": "",
        }
        values.update(over)
        return values

    def counts(self) -> tuple[int, int]:
        rows = self.sql(
            "SELECT state, COUNT(*) FROM permits GROUP BY state ORDER BY state"
        )
        by_state = {str(state): int(n) for state, n in rows}
        open_n = sum(n for state, n in by_state.items() if state in ("issued", "open"))
        cancelled = sum(
            n for state, n in by_state.items() if state.startswith("cancelled")
        )
        return open_n, cancelled

    def test_identical_open_permit_refused_until_cancelled(self) -> None:
        self.post_ok("/permits", self.fields())
        self.assertEqual(self.counts(), (1, 0))

        body = self.post_ok("/permits", self.fields(permit_id="PT-12100B"))
        self.assertIn("PT-12100", body)
        self.assertIn("already recorded", body)
        self.assertEqual(self.counts(), (1, 0))

        csv_text = (
            b"permit_id,type,site,location,company_id,issued_by,"
            b"starts_at,ends_at,state,workers,controls,closed_at,"
            b"close_note\n"
            b"PT-12100D,lifting,Alpha Yard12100,Bay 12100,Steel12100,"
            b"Lead12100,2027-01-11T08:00,2027-01-11T16:00,open,"
            b"E12100A,lift director present12100,,\n"
        )
        _status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits.csv", csv_text)},
        )
        self.assertIn("0 imported", body)
        self.assertIn("PT-12100", body)
        self.assertEqual(self.counts(), (1, 0))

        self.post_ok(
            "/permits",
            self.fields(permit_id="PT-12101", location="Bay 12101"),
        )
        self.assertEqual(self.counts(), (2, 0))

        permits = self.c.request("GET", "/permits")[2]
        match = re.search(r"action='/permits/(\d+)/cancel'", permits)
        self.assertIsNotNone(match, permits[-1200:])
        assert match is not None
        self.post_ok(
            f"/permits/{match.group(1)}/cancel",
            {
                "cancelled_at": "2027-01-11T09:00",
                "reason": "entered twice12100",
            },
        )
        self.assertEqual(self.counts(), (1, 1))

        self.post_ok("/permits", self.fields(permit_id="PT-12100C"))
        self.assertEqual(self.counts(), (2, 1))
