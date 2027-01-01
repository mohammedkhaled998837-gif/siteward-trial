"""Mistyped weight-unit correction on a lift plan.

Hand calculation first (today 2027-01-11): load 18 on chart 24
= 18/24 = 75.00% of chart, critical at threshold 75, whatever
the unit. The unit typed kg (real t) leaves the approved plan
reading a thousandfold light. Correcting kg -> t keeps the
figures, 75.00% and the critical flag, names old -> new, and
resets the approval. Blank, unchanged and reasonless
corrections, a correction onto an identical standing plan, and
corrections on completed/withdrawn plans are refused.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftWeightUnitTypoMain2310S40Tests(unittest.TestCase):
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

    def make_site(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Alpha2310S40",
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

    def make_plan(self, plan_id: str, unit: str) -> None:
        status, body = self.post(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": "1",
                "crane": "TC-2310S40",
                "load_description": "Beam2310S40",
                "load_weight": "18",
                "weight_unit": unit,
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": "Omar2310S40",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))

    def correct(
        self, pk: int, unit: str, reason: str = "unit mistyped"
    ) -> tuple[str, str]:
        return self.post(
            f"/lifts/{pk}",
            {
                "form": "correct_weight_unit",
                "weight_unit": unit,
                "reason": reason,
                "actor": "Lead2310S40",
                "event_date": "2027-01-11",
            },
        )

    def test_weight_unit_typo_corrected_approval_resets(self) -> None:
        self.make_site()
        self.make_plan("LP-2310S40A", "kg")
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2310S40",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("75.00% of chart", body)
        self.assertIn("Load: 18 kg", body)
        self.assertIn("approved by Dana2310S40", body)
        self.assertIn("correct_weight_unit", body)

        for unit, reason, needle in (
            ("", "unit mistyped", "weight_unit is empty"),
            ("kg", "unit mistyped", "unchanged"),
            ("t", "", "reason is empty"),
        ):
            _status, body = self.correct(1, unit, reason)
            self.assertIn(needle, body, (unit, reason))
            standing = self.get("/lifts/1")
            self.assertIn("Load: 18 kg", standing)
            self.assertIn("approved by Dana2310S40", standing)

        status, _ = self.correct(1, "t")
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("Load: 18 t", body)
        self.assertIn("Chart capacity: 24 t", body)
        self.assertIn("75.00% of chart", body)
        self.assertIn("<b>critical</b>", body)
        self.assertIn("weight_unit kg -&gt; t", body)
        self.assertIn("unit mistyped", body)
        # Approval given for figures in the typed unit resets.
        self.assertNotIn("approved by Dana2310S40", body)
        self.assertIn(",18,t,", self.get("/lifts.csv"))

        # Identical standing plan: C corrected onto D's unit is
        # refused naming D, C stands as typed.
        self.make_plan("LP-2310S40C", "lb")
        self.make_plan("LP-2310S40D", "tonne")
        _status, body = self.correct(2, "tonne")
        self.assertIn("LP-2310S40D", body)
        self.assertIn("Load: 18 lb", self.get("/lifts/2"))

        # Withdrawn plan refused.
        status, _ = self.post(
            "/lifts/2",
            {
                "form": "withdraw",
                "reason": "lift called off",
                "actor": "Lead2310S40",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        _status, body = self.correct(2, "kg")
        self.assertIn("withdrawn", body)
        self.assertIn("Load: 18 lb", self.get("/lifts/2"))

        # Completed plan refused: re-approve A, complete it.
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2310S40",
                "approved_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "complete",
                "completed_date": "2027-01-11",
                "actor": "Lead2310S40",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        _status, body = self.correct(1, "kg")
        self.assertIn("completed", body)
        self.assertIn("Load: 18 t", self.get("/lifts/1"))


if __name__ == "__main__":
    unittest.main()
