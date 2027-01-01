"""Permit issuer typo corrected (wd2480).

Hand calculation first (today 2027-01-11): PT-2480 lifting at
Alpha Yard2480, issued by "Danna2480" (typo for Dana2480),
2027-01-11T08:00 to 16:00: open 1, ending today. Correcting
the issuer with a written reason leaves the state and window
standing, names old -> new and the reason on the permits
page, and the permit-board CSV carries Dana2480. Blank, same
name and no reason are refused by name and store nothing.
"""

import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitIssuerTypo2480Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Issuer2480 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2480",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2480",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2480", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2480A,Sara2480,Operator,Alpha Yard2480,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-2480",
                "type": "lifting",
                "site": "Alpha Yard2480",
                "location": "Bay 2480",
                "company_id": "Steel2480",
                "issued_by": "Danna2480",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E2480A",
                "controls": "lift director present",
                "work_ended_at": "",
            },
        )
        permits = self.get_ok("/permits")
        match = re.search(r"action='/permits/(\d+)/extend'", permits)
        self.assertIsNotNone(match, permits[-1200:])
        assert match is not None
        self.pk = match.group(1)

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

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {"issued_by": "Dana2480", "reason": "name misspelled2480"}
        fields.update(over)
        status, _h, body = self.c.post(f"/permits/{self.pk}/correct-issuer", fields)
        return status, str(body)

    def test_issuer_typo_corrected_state_stands(self) -> None:
        page = self.get_ok("/permits")
        self.assertIn("Danna2480", page)
        self.assertIn("open: 1", page)

        for over, needle in (
            ({"issued_by": ""}, "issued_by is empty"),
            ({"issued_by": "Danna2480"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn("Danna2480", self.get_ok("/permits"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/permits")
        self.assertIn("Dana2480", page)
        self.assertIn("Danna2480", page)  # old name in correction note
        self.assertIn("name misspelled2480", page)
        self.assertIn("open: 1", page)
        self.assertIn("2027-01-11T08:00", page)
        self.assertIn("2027-01-11T16:00", page)
        csv_body = self.get_ok("/permit-board.csv?asof=2027-01-11")
        self.assertIn("Dana2480", csv_body)
        # wd2565: the old name is now named in the CSV
        # correction_note column as history; counts unchanged.
        self.assertIn("Danna2480", csv_body)


if __name__ == "__main__":
    unittest.main()
