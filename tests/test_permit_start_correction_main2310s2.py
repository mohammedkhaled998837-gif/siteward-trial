"""Mistyped permit starts_at correctable (main2310-site-2).

Hand calculation first (today 2027-01-11): site Alpha2310S2 opened
2026-12-01, worker E2310S2 hired 2027-01-05. PT-2310S2 electrical
typed 2027-01-11T09:00 to 16:00 (7 hours), open 1; the real start
was 08:00 (8 hours). Correcting starts_at with a written reason
names old -> new and the reason, the end and open count stand.
Blank, identical, no reason, an invalid moment, a start not before
the end, a start before the named worker was hired, and a start
before the site opened are refused by name and store nothing.
"""

import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitStartCorrectionMain2310S2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Start2310S2 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2310S2",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2310S2",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel2310S2", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E2310S2,Sara2310S2,Electrician,Alpha2310S2,2027-01-05,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "PT-2310S2",
                "type": "electrical",
                "site": "Alpha2310S2",
                "location": "Bay 2310S2",
                "company_id": "Steel2310S2",
                "issued_by": "Dana2310S2",
                "starts_at": "2027-01-11T09:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E2310S2",
                "controls": "locks applied",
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
        fields = {"starts_at": "2027-01-11T08:00", "reason": "start mistyped2310S2"}
        fields.update(over)
        status, _h, body = self.c.post(f"/permits/{self.pk}/correct-start", fields)
        return status, str(body)

    def test_mistyped_start_corrected_window_stands(self) -> None:
        page = self.get_ok("/permits")
        self.assertIn("2027-01-11T09:00", page)
        self.assertIn("open: 1", page)

        for over, needle in (
            ({"starts_at": ""}, "starts_at is empty"),
            ({"starts_at": "2027-01-11T09:00"}, "already"),
            ({"reason": ""}, "reason is empty"),
            ({"starts_at": "not-a-moment"}, "starts_at"),
            ({"starts_at": "2027-01-11T16:00"}, "ends_at"),
            ({"starts_at": "2027-01-04T08:00"}, "2027-01-05"),
            ({"starts_at": "2026-11-30T08:00"}, "2026-12-01"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body, over)
            self.assertIn("2027-01-11T09:00", self.get_ok("/permits"))

        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/permits")
        self.assertIn("2027-01-11T08:00", page)
        self.assertIn("2027-01-11T09:00", page)  # old start in note
        self.assertIn("start mistyped2310S2", page)
        self.assertIn("2027-01-11T16:00", page)
        self.assertIn("open: 1", page)


if __name__ == "__main__":
    unittest.main()
