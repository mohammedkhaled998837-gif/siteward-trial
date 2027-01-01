"""Lift director name typo on an approved lift plan.

Hand calculation first (today 2027-01-11): load 10 t on chart
20 t = 50.00% of chart. Plan approved 2027-01-10 by the lift
director, written Danna2462, corrected to Dana2462 with a
reason: the approval date and figures stand, the old name and
reason are named, and the CSV carries Dana2462. Blank name,
same name and no reason are refused by name and change nothing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftDirectorTypoWd2462Tests(unittest.TestCase):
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

    def test_director_typo_corrected_approval_stands(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Yard2462",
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
                "plan_id": "LP-2462",
                "site_id": "1",
                "crane": "TC-2462",
                "load_description": "Beam2462",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar2462",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Danna2462",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("50.00% of chart", body)
        self.assertIn("approved by Danna2462 on 2027-01-10", body)

        # Refusals by name, nothing changed.
        for fields, needle in (
            ({"approved_by": "", "reason": "typo"}, "approved_by"),
            ({"approved_by": "Danna2462", "reason": "typo"}, "unchanged"),
            ({"approved_by": "Dana2462", "reason": ""}, "reason"),
        ):
            _status, body = self.post(
                "/lifts/1",
                {
                    "form": "correct_approved_by",
                    "actor": "Lead2462",
                    "event_date": "2027-01-11",
                    **fields,
                },
            )
            self.assertIn(needle, body)
            self.assertIn("approved by Danna2462 on 2027-01-10", self.get("/lifts/1"))

        status, _ = self.post(
            "/lifts/1",
            {
                "form": "correct_approved_by",
                "approved_by": "Dana2462",
                "reason": "director name misspelled on plan",
                "actor": "Lead2462",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("approved by Dana2462 on 2027-01-10", body)
        self.assertIn("Danna2462", body)  # old name in correction note
        self.assertIn("director name misspelled on plan", body)
        self.assertIn("50.00% of chart", body)
        self.assertIn("operator Omar2462", body)
        csv_body = self.get("/lifts.csv")
        self.assertIn("Dana2462", csv_body)
