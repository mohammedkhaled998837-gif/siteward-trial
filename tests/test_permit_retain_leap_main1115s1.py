"""Retained permit closed on leap day: retain-until must be a real date.

Hand calculation first (today 2028-03-01):
- CS-1115S1 closed 2028-02-29: 2029 has no 29 Feb, so at least
  1 year of retention (1926.1205(f)) ends 2029-03-01, never the
  nonexistent 2029-02-29.
- CS-1115S2 closed 2028-02-28: retain until 2029-02-28.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitRetainLeapMain1115s1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 3, 1)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1115S1",
                "street_address": "1 Walk Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-02-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/companies",
            {
                "name": "OWN1115S1",
                "kind": "own",
                "contact": "OWN1115S1 contact",
                "scope": "site work",
            },
        )
        self.c.post("/settings", {"import_date_format": "MDY"})
        roster = (
            "employee_id,full_name,job_title,site,hire_date,employment_type\n"
            "W1115S1,Worker 1115S1,Hand,Alpha1115S1,2028-02-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def issue_and_close(self, permit_id: str, day: str, close_day: str) -> None:
        self.post_ok(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "confined_space",
                "site": "Alpha1115S1",
                "location": "Tank1115S1",
                "company_id": "OWN1115S1",
                "issued_by": "Sup1115S1",
                "starts_at": f"{day}T08:00",
                "ends_at": f"{close_day}T13:00",
                "workers": "W1115S1",
                "controls": "attendant W1115S1; rescue plan RP-1115S1",
            },
        )
        pid = self.sql("SELECT id FROM permits WHERE permit_id=?", (permit_id,))[0][0]
        self.post_ok(
            f"/permits/{pid}/close",
            {"reason": "all entrants out", "closed_at": f"{close_day}T12:00"},
        )
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (pid,)),
            [("cancelled_retained",)],
        )

    def test_leap_day_closure_retain_until_is_real_date(self) -> None:
        self.issue_and_close("CS-1115S1", "2028-02-29", "2028-02-29")
        self.issue_and_close("CS-1115S2", "2028-02-27", "2028-02-28")

        _s, _h, body = self.c.request("GET", "/permits")
        self.assertIn("retain until 2029-03-01", body)
        self.assertIn("retain until 2029-02-28", body)
        self.assertNotIn("2029-02-29", body)


if __name__ == "__main__":
    unittest.main()
