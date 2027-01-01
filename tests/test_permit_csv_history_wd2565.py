"""Permit correction history named in CSV export (wd2565).

Hand calculation first (today 2027-01-11): PT-2565 lifting at
Alpha Yard2565, location "Bay 2565 nrth" (typo for
"Bay 2565 north"), issued by "Danna2565" (typo for "Dana2565"),
2027-01-11T08:00 to 16:00: open 1, ending today. Correcting the
location, then the issuer, each with a written reason leaves the
state and window standing, and both corrections old -> new with
their reasons must be named on the permits page and in the
permit-board CSV correction_note column, so whoever receives the
file does not see the corrected values as the first recording.
Blank location and no reason are refused by name and store
nothing.
"""

import csv
import io
import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitCsvHistoryWd2565Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Permit2565 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2565",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2565",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2565", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2565A,Sara2565,Operator,Alpha Yard2565,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-2565",
                "type": "lifting",
                "site": "Alpha Yard2565",
                "location": "Bay 2565 nrth",
                "company_id": "Steel2565",
                "issued_by": "Danna2565",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E2565A",
                "controls": "lift director present2565",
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

    def test_correction_history_named_in_csv_state_stands(self) -> None:
        page = self.get_ok("/permits")
        self.assertIn("Bay 2565 nrth", page)
        self.assertIn("open: 1", page)

        for over, needle in (
            ({"location": ""}, "location is empty"),
            ({"reason": ""}, "reason is empty"),
        ):
            fields = {"location": "Bay 2565 north", "reason": "location misspelled2565"}
            fields.update(over)
            _status, _h, body = self.c.post(
                f"/permits/{self.pk}/correct-location", fields
            )
            self.assertIn(needle, str(body))
            self.assertIn("Bay 2565 nrth", self.get_ok("/permits"))

        status, _h, _b = self.c.post(
            f"/permits/{self.pk}/correct-location",
            {"location": "Bay 2565 north", "reason": "location misspelled2565"},
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.c.post(
            f"/permits/{self.pk}/correct-issuer",
            {"issued_by": "Dana2565", "reason": "issuer misspelled2565"},
        )
        self.assertTrue(status.startswith("303"), status)

        page = self.get_ok("/permits")
        self.assertIn("Bay 2565 north", page)
        self.assertIn("Bay 2565 nrth", page)
        self.assertIn("location misspelled2565", page)
        self.assertIn("Danna2565", page)
        self.assertIn("issuer misspelled2565", page)
        self.assertIn("open: 1", page)
        self.assertIn("2027-01-11T08:00", page)
        self.assertIn("2027-01-11T16:00", page)

        rows = list(
            csv.DictReader(
                io.StringIO(self.get_ok("/permit-board.csv?asof=2027-01-11"))
            )
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["location"], "Bay 2565 north")
        self.assertEqual(rows[0]["issued_by"], "Dana2565")
        note = rows[0]["correction_note"]
        self.assertIn("Bay 2565 nrth", note)
        self.assertIn("Bay 2565 north", note)
        self.assertIn("location misspelled2565", note)
        self.assertIn("Danna2565", note)
        self.assertIn("Dana2565", note)
        self.assertIn("issuer misspelled2565", note)


if __name__ == "__main__":
    unittest.main()
