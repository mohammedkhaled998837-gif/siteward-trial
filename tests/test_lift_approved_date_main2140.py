"""Mistyped lift approval date correction.

Hand calculation first (today 2027-01-11): load 10 t on chart
20 t = 50.00%. Approval typed 2027-01-10, really 2027-01-07,
so completing 2027-01-08 is refused naming 2027-01-10.
Correcting the approval date to 2027-01-07 stands and the
same completion then stands. Blank, future, identical and
before-opening corrections are refused; after completion,
correcting past the completed date is refused naming it.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftApprovedDateMain2140Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return str(status), str(body)

    def get(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def correct(self, approved_date: str) -> tuple[str, str]:
        return self.post(
            "/lifts/1",
            {
                "form": "correct_approved_date",
                "approved_date": approved_date,
                "reason": "approval date mistyped on plan",
                "actor": "Lead2140S3",
                "event_date": "2027-01-11",
            },
        )

    def test_approved_date_corrected_completion_stands(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Alpha2140S3",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts",
            {
                "plan_id": "LP-2140S3",
                "site_id": "1",
                "crane": "TC-2140S3",
                "load_description": "Beam2140S3",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar2140S3",
                "planned_date": "2027-01-09",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2140S3",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("50.00% of chart", body)
        self.assertIn("approved by Dana2140S3 on 2027-01-10", body)
        self.assertIn("correct_approved_date", body)

        _status, body = self.post(
            "/lifts/1",
            {
                "form": "complete",
                "completed_date": "2027-01-08",
                "actor": "Lead2140S3",
            },
        )
        self.assertIn("before the approval date 2027-01-10", body)

        for value, needle in (
            ("", "approved_date is empty"),
            ("2027-01-12", "2027-01-12"),
            ("2027-01-10", "unchanged"),
            ("2026-11-30", "2026-12-01"),
        ):
            _status, body = self.correct(value)
            self.assertIn(needle, body, value)
            self.assertIn("approved by Dana2140S3 on 2027-01-10", self.get("/lifts/1"))

        status, _ = self.correct("2027-01-07")
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("approved by Dana2140S3 on 2027-01-07", body)
        self.assertIn("approved_date 2027-01-10 -&gt; 2027-01-07", body)
        self.assertIn("approval date mistyped on plan", body)

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "complete",
                "completed_date": "2027-01-08",
                "actor": "Lead2140S3",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        self.assertIn("completed 2027-01-08", self.get("/lifts/1"))

        _status, body = self.correct("2027-01-09")
        self.assertIn("completed_date 2027-01-08", body)
        self.assertIn("approved by Dana2140S3 on 2027-01-07", self.get("/lifts/1"))


if __name__ == "__main__":
    unittest.main()
