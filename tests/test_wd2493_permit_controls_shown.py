"""Permit controls shown (wd2493).

Hand calculation first (today 2027-01-11): PT-2493 lifting at
Alpha Yard2493, Bay 2493 north, 2027-01-11T08:00 to 16:00,
controls entered "lift director present2493; tag lines2493":
open 1, ending today. The entered controls are named on the
permits page and in the permit-board CSV; state and window
stand.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitControlsShown2493Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Controls2493 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2493",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2493",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2493", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2493A,Sara2493,Operator,Alpha Yard2493,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-2493",
                "type": "lifting",
                "site": "Alpha Yard2493",
                "location": "Bay 2493 north",
                "company_id": "Steel2493",
                "issued_by": "Dana2493",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E2493A",
                "controls": "lift director present2493; tag lines2493",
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

    def test_entered_controls_named_page_and_csv(self) -> None:
        page = self.get_ok("/permits")
        self.assertIn("open: 1", page)
        self.assertIn("lift director present2493; tag lines2493", page)
        self.assertIn("2027-01-11T08:00", page)
        self.assertIn("2027-01-11T16:00", page)
        board = self.get_ok("/permit-board?asof=2027-01-11")
        self.assertIn("lift director present2493; tag lines2493", board)
        csv_body = self.get_ok("/permit-board.csv?asof=2027-01-11")
        self.assertIn("controls", csv_body.splitlines()[0])
        self.assertIn("lift director present2493; tag lines2493", csv_body)


if __name__ == "__main__":
    unittest.main()
