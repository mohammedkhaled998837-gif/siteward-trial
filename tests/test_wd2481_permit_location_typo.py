"""Permit location typo corrected (wd2481).

Hand calculation first (today 2027-01-11): PT-2481 lifting at
Alpha Yard2481, location "Bay 2481 nrth" (typo for
"Bay 2481 north"), 2027-01-11T08:00 to 16:00: open 1, ending
today. Correcting the location with a written reason leaves
the state and window standing, names old -> new and the
reason on the permits page, and the permit-board CSV carries
the corrected location. Blank, same location and no reason
are refused by name and store nothing.
"""

import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitLocationTypo2481Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Location2481 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2481",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2481",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2481", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2481A,Sara2481,Operator,Alpha Yard2481,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-2481",
                "type": "lifting",
                "site": "Alpha Yard2481",
                "location": "Bay 2481 nrth",
                "company_id": "Steel2481",
                "issued_by": "Dana2481",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E2481A",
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
        fields = {"location": "Bay 2481 north", "reason": "location misspelled2481"}
        fields.update(over)
        status, _h, body = self.c.post(f"/permits/{self.pk}/correct-location", fields)
        return status, str(body)

    def test_location_typo_corrected_state_stands(self) -> None:
        page = self.get_ok("/permits")
        self.assertIn("Bay 2481 nrth", page)
        self.assertIn("open: 1", page)

        for over, needle in (
            ({"location": ""}, "location is empty"),
            ({"location": "Bay 2481 nrth"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertIn("Bay 2481 nrth", self.get_ok("/permits"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/permits")
        self.assertIn("Bay 2481 north", page)
        self.assertIn("Bay 2481 nrth", page)  # old location in correction note
        self.assertIn("location misspelled2481", page)
        self.assertIn("open: 1", page)
        self.assertIn("2027-01-11T08:00", page)
        self.assertIn("2027-01-11T16:00", page)
        csv_body = self.get_ok("/permit-board.csv?asof=2027-01-11")
        self.assertIn("Bay 2481 north", csv_body)
        # wd2565: the old location is now named in the CSV
        # correction_note column, so it appears as history; the
        # corrected location and counts above are unchanged.
        self.assertIn("Bay 2481 nrth", csv_body)


if __name__ == "__main__":
    unittest.main()
