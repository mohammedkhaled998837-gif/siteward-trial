"""Mistyped crane lift radius correction.

Hand calculation first (today 2027-01-11): load 18 t on chart
24 t read at the real 20 m radius = 18/24 = 75.00% of chart,
critical at threshold 75. The radius typed 30 m stands approved
at the wrong radius. Correcting 30 m -> 20 m keeps 75.00% and
the critical flag, names old -> new, and resets the approval
given at the typed radius. Blank, zero, negative, unchanged,
unitless and reasonless corrections are refused unchanged.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftRadiusTypoMain2310S34Tests(unittest.TestCase):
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

    def correct(
        self,
        radius: str,
        unit: str = "m",
        reason: str = "radius mistyped",
    ) -> tuple[str, str]:
        return self.post(
            "/lifts/1",
            {
                "form": "correct_radius",
                "radius": radius,
                "radius_unit": unit,
                "reason": reason,
                "actor": "Lead2310S34",
                "event_date": "2027-01-11",
            },
        )

    def test_radius_typo_corrected_approval_resets(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Alpha2310S34",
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
                "plan_id": "LP-2310S34",
                "site_id": "1",
                "crane": "TC-2310S34",
                "load_description": "Beam2310S34",
                "load_weight": "18",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "30",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": "Omar2310S34",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2310S34",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("75.00% of chart", body)
        self.assertIn("at radius 30 m", body)
        self.assertIn("approved by Dana2310S34", body)

        for radius, unit, reason, needle in (
            ("", "m", "radius mistyped", "radius is empty"),
            ("0", "m", "radius mistyped", "not a positive number"),
            ("-5", "m", "radius mistyped", "not a positive number"),
            ("30", "m", "radius mistyped", "unchanged"),
            ("20", "", "radius mistyped", "radius_unit is empty"),
            ("20", "m", "", "reason is empty"),
        ):
            _status, body = self.correct(radius, unit, reason)
            self.assertIn(needle, body, (radius, unit, reason))
            standing = self.get("/lifts/1")
            self.assertIn("at radius 30 m", standing)
            self.assertIn("approved by Dana2310S34", standing)

        status, _ = self.correct("20")
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("at radius 20 m", body)
        self.assertIn("75.00% of chart", body)
        self.assertIn("<b>critical</b>", body)
        self.assertIn("radius 30 m -&gt; 20 m", body)
        self.assertIn("radius mistyped", body)
        # Approval given at the typed radius resets.
        self.assertNotIn("approved by Dana2310S34", body)
        self.assertIn(",20,m,", self.get("/lifts.csv"))


if __name__ == "__main__":
    unittest.main()
