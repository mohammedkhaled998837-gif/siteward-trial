"""Ended company with a still-open permit is named on Today.

Hand calculation first (today 2027-01-11):
- Steel2431 engagement ended 2027-01-10 (1 day ago).
- PT-2431 (Steel2431) started 2027-01-09, entered end
  2027-01-12T16:00, still open: it must stay named on the
  morning list until it is closed/cancelled or the engagement
  is reopened.
- PT2-2431 belongs to Crane2431, still engaged, same window:
  not in that card.
Closing PT-2431 on 2027-01-11 clears only its line.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EndedCompanyOpenPermitWd2431Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Ended2431 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2431",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2431",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2431", "kind": "subcontractor"})
        self.post_ok("/companies", {"name": "Crane2431", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2431A,Sara2431,Operator,Alpha Yard2431,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, company in (
            ("PT-2431", "Steel2431"),
            ("PT2-2431", "Crane2431"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "lifting",
                    "site": "Alpha Yard2431",
                    "location": "Bay 2431",
                    "company_id": company,
                    "issued_by": "Lead2431",
                    "starts_at": "2027-01-09T08:00",
                    "ends_at": "2027-01-12T16:00",
                    "workers": "E2431A",
                    "controls": "lift director present",
                    "work_ended_at": "",
                },
            )
        conn = sqlite3.connect(self.db)
        steel = conn.execute(
            "SELECT id FROM companies WHERE name='Steel2431'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/companies/{steel}/end",
            {"ended_date": "2027-01-10", "reason": "scope complete2431"},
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

    def test_ended_company_open_permit_named_until_closed(self) -> None:
        today = self.get_ok("/")
        self.assertIn("Ended companies with open permits", today)
        card = today.split("Ended companies with open permits", 1)[1].split(
            "<div class='card'>", 1
        )[0]
        self.assertIn("PT-2431", card)
        self.assertIn("Steel2431", card)
        self.assertIn("2027-01-10", card)
        self.assertIn("Alpha Yard2431", card)
        self.assertNotIn("PT2-2431", card)
        self.assertNotIn("Crane2431", card)

        # Reopening the app keeps the line.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("PT-2431", self.get_ok("/"))

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM permits WHERE permit_id='PT-2431'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/permits/{pk}/close",
            {"closed_at": "2027-01-11T09:00", "reason": "lift done2431, area checked"},
        )
        today_after = self.get_ok("/")
        card_after = today_after.split("Ended companies with open permits", 1)[1].split(
            "<div class='card'>", 1
        )[0]
        self.assertNotIn("PT-2431", card_after)


if __name__ == "__main__":
    unittest.main()
