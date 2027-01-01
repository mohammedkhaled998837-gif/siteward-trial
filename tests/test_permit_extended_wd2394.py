"""QUEUE job 16: permit extended before expiry.

Hand calculation first (today 2027-01-11):
- PT-2394 lifting at Alpha Yard2394 ends 2027-01-12T16:00.
  Extended before expiry to 2027-01-14T16:00 with a written
  reason, so on 2027-01-13 it is not expired-unclosed, and on
  2027-01-15 it is named expired-unclosed 1 day past the new
  end.
- PT2-2394 ends 2027-01-12T16:00 unextended, so on
  2027-01-13 it is named expired-unclosed 1 day.
The permits screen names the new end and the extension
reason; reopening the app keeps both.
"""

import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitExtendedWd2394Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Extend2394 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2394",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2394",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2394", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2394A,Sara2394,Operator,Alpha Yard2394,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id in ("PT-2394", "PT2-2394"):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "lifting",
                    "site": "Alpha Yard2394",
                    "location": f"Bay 2394 {permit_id}",
                    "company_id": "Steel2394",
                    "issued_by": "Lead2394",
                    "starts_at": "2027-01-10T08:00",
                    "ends_at": "2027-01-12T16:00",
                    "workers": "E2394A",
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

    def test_extension_moves_expiry_and_names_reason(self) -> None:
        permits = self.get_ok("/permits")
        match = re.search(r"action='/permits/(\d+)/extend'", permits)
        self.assertIsNotNone(match, permits[-1200:])
        assert match is not None
        self.post_ok(
            f"/permits/{match.group(1)}/extend",
            {
                "ends_at": "2027-01-14T16:00",
                "reason": "crane2394 weather delay, issuer extended",
            },
        )
        permits = self.get_ok("/permits")
        self.assertIn("2027-01-14T16:00", permits)
        self.assertIn("crane2394 weather delay", permits)

        # 2027-01-13: only the unextended permit is overdue.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 13)))
        today = self.get_ok("/")
        self.assertIn("Expired-unclosed permits", today)
        self.assertIn("PT2-2394", today)
        self.assertNotIn("PT-2394", today.replace("PT2-2394", ""))

        # 2027-01-15: the extended permit is 1 day past its
        # new end and named with that end.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        today = self.get_ok("/")
        self.assertIn("PT-2394", today)
        self.assertIn("2027-01-14T16:00", today)


if __name__ == "__main__":
    unittest.main()
