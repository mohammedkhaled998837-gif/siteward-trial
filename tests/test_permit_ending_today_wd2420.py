"""Permit ending today is named on the morning list.

Hand calculation first (today 2027-01-11):
- PT-2420 ends 2027-01-11T16:00: ending today, not overdue.
- PT2-2420 ends 2027-01-12T16:00: not ending today.
- PT3-2420 ends 2027-01-10T16:00: expired-unclosed, 1 day.
Extending PT-2420 to 2027-01-13T16:00 with a reason removes
it from ending-today; reopening keeps that.
"""

import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitEndingTodayWd2420Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Ending2420 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2420",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2420",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2420", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2420A,Sara2420,Operator,Alpha Yard2420,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, ends_at in (
            ("PT-2420", "2027-01-11T16:00"),
            ("PT2-2420", "2027-01-12T16:00"),
            ("PT3-2420", "2027-01-10T16:00"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "lifting",
                    "site": "Alpha Yard2420",
                    "location": "Bay 2420",
                    "company_id": "Steel2420",
                    "issued_by": "Lead2420",
                    "starts_at": "2027-01-09T08:00",
                    "ends_at": ends_at,
                    "workers": "E2420A",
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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def test_permit_ending_today_named_until_extended(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Permits ending today", today)
        ending = today.split("Permits ending today", 1)[1].split(
            "Expired-unclosed permits", 1
        )[0]
        self.assertIn("PT-2420", ending)
        self.assertIn("2027-01-11T16:00", ending)
        self.assertIn("Alpha Yard2420", ending)
        self.assertNotIn("PT2-2420", ending)
        self.assertNotIn("PT3-2420", ending)
        expired = today.split("Expired-unclosed permits", 1)[1]
        self.assertIn("PT3-2420", expired)
        self.assertIn("1 day overdue", expired)

        permits = self.get_ok("/permits")
        match = re.search(r"action='/permits/(\d+)/extend'", permits)
        self.assertIsNotNone(match, permits[-1200:])
        assert match is not None
        self.post_ok(
            f"/permits/{match.group(1)}/extend",
            {
                "ends_at": "2027-01-13T16:00",
                "reason": "crane2420 weather delay, issuer extended",
            },
        )

        # Reopen on the same day: PT-2420 no longer ends today.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today = self.get_ok("/")
        ending = today.split("Permits ending today", 1)[1].split(
            "Expired-unclosed permits", 1
        )[0]
        self.assertNotIn("PT-2420", ending)
        self.assertIn("PT3-2420", today)


if __name__ == "__main__":
    unittest.main()
