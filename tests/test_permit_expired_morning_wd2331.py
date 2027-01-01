"""QUEUE job 23: an expired-unclosed permit stays on the morning list.

Hand calculation first (today 2027-01-11):
- HW-2331 hot_work at Alpha Yard, entered window
  2027-01-08T08:00 to 2027-01-09T17:00, never closed:
  expired-unclosed, 2027-01-11 minus 2027-01-09 = 2 days overdue.
  It must be named on Today (the morning list) with its site,
  entered end, and the 2 days, and reopening the app on the same
  database must keep it listed -- no timer or cleanup closes it.
- HW-2332 ends 2027-01-12: still active, not on the overdue list.
- Closing HW-2331 on the permits screen (closed_at
  2027-01-11T09:00, reason recorded) is the outcome that removes
  it from Today; the permits page then reads it closed.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitExpiredMorningWd2331Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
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
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Welder,Alpha Yard,"
            b"2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.permit("HW-2331", "2027-01-08T08:00", "2027-01-09T17:00")
        self.permit("HW-2332", "2027-01-11T08:00", "2027-01-12T17:00")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def permit(self, permit_id: str, starts_at: str, ends_at: str) -> None:
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": "Alpha Yard",
                "location": "Bay 3",
                "company_id": "OWN",
                "issued_by": "Dan",
                "starts_at": starts_at,
                "ends_at": ends_at,
                "workers": "E1",
                "controls": "fire watch",
                "work_ended_at": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

    def test_expired_unclosed_permit_on_today_until_closed(self) -> None:
        permits = self.get_ok("/permits")
        self.assertIn("expired-unclosed: 1", permits)

        today = self.get_ok("/")
        self.assertIn("Expired-unclosed permits", today)
        self.assertIn("HW-2331", today)
        self.assertIn("Alpha Yard", today)
        self.assertIn("2027-01-09T17:00", today)
        self.assertIn("2 days overdue", today)
        self.assertNotIn("HW-2332", today)

        # Reopening the app on the same database keeps it listed.
        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today_again = self.get_ok("/", reopened)
        self.assertIn("HW-2331", today_again)
        self.assertIn("2 days overdue", today_again)

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM permits WHERE permit_id='HW-2331'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/permits/{pk}/close",
            {"closed_at": "2027-01-11T09:00", "reason": "work done, area checked"},
        )
        today_after = self.get_ok("/")
        self.assertNotIn("HW-2331", today_after)
        permits_after = self.get_ok("/permits")
        self.assertNotIn("expired-unclosed: 1", permits_after)
        self.assertIn("closed: 1", permits_after)
        self.assertIn("work done, area checked", permits_after)


if __name__ == "__main__":
    unittest.main()
