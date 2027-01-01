"""Mistyped crane lift critical-threshold correction.

Hand calculation first (today 2027-01-11): load 18 t on chart
24 t = 18/24 = 75.00% of chart. The site rule threshold 75
typed as 95 hides the critical flag (75.00 < 95, critical: 0).
Correcting 95 -> 75 stands: 75.00 >= 75, critical flag and
count 1, CSV critical=yes, old -> new named. The approval was
given under the wrong flag, so it resets for re-approval.
Blank, zero, above-100, unchanged and reasonless corrections
are refused with nothing changed.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftThresholdTypoMain2310S29Tests(unittest.TestCase):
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
        self, value: str, reason: str = "threshold mistyped"
    ) -> tuple[str, str]:
        return self.post(
            "/lifts/1",
            {
                "form": "correct_threshold",
                "critical_threshold_percent": value,
                "reason": reason,
                "actor": "Lead2310S29",
                "event_date": "2027-01-11",
            },
        )

    def test_threshold_typo_corrected_critical_stands(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Alpha2310S29",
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
                "plan_id": "LP-2310S29",
                "site_id": "1",
                "crane": "TC-2310S29",
                "load_description": "Beam2310S29",
                "load_weight": "18",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "95",
                "operator": "Omar2310S29",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2310S29",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("75.00% of chart", body)
        self.assertIn("95.00% as entered", body)
        self.assertNotIn("<b>critical</b>", body)
        self.assertIn("critical: 0", self.get("/lifts"))

        for value, needle in (
            ("", "critical_threshold_percent is empty"),
            ("0", "not a positive number"),
            ("101", "above 100"),
            ("95", "unchanged"),
        ):
            _status, body = self.correct(value)
            self.assertIn(needle, body, value)
            self.assertIn("95.00% as entered", self.get("/lifts/1"))
        _status, body = self.correct("75", reason="")
        self.assertIn("reason is empty", body)
        self.assertIn("95.00% as entered", self.get("/lifts/1"))

        status, _ = self.correct("75")
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("75.00% as entered", body)
        self.assertIn("<b>critical</b>", body)
        self.assertIn("critical_threshold_percent 95 -&gt; 75", body)
        self.assertIn("threshold mistyped", body)
        # Approval given under the wrong flag resets.
        self.assertNotIn("approved by Dana2310S29", body)
        self.assertIn("critical: 1", self.get("/lifts"))
        self.assertIn(",yes,", self.get("/lifts.csv"))


if __name__ == "__main__":
    unittest.main()
