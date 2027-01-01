"""Mistyped crane name correction on a lift plan.

Hand calculation first (today 2027-01-11): load 18 t on chart
24 t = 18/24 = 75.00% of chart, critical at threshold 75.
The crane typed TC-2310S41A-9 is not the crane coming
(TC-2310S41A-8), yet the approval stands for the typed crane.
Correcting the name keeps 75.00% and the critical flag, names
old -> new, and resets the approval given for the typed crane.
Correcting onto an otherwise identical plan's crane is refused
naming that plan; blank, unchanged and reasonless corrections
are refused with the approval standing.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LiftCraneTypoMain2310S41Tests(unittest.TestCase):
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

    def record(self, plan_id: str, crane: str) -> None:
        status, _ = self.post(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": "1",
                "crane": crane,
                "load_description": "Beam2310S41",
                "load_weight": "18",
                "weight_unit": "t",
                "weight_source": "Maker plate",
                "radius": "20",
                "radius_unit": "m",
                "chart_capacity": "24",
                "critical_threshold_percent": "75",
                "operator": "Omar2310S41",
                "planned_date": "2027-01-12",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)

    def correct(self, crane: str, reason: str = "crane mistyped") -> tuple[str, str]:
        return self.post(
            "/lifts/1",
            {
                "form": "correct_crane",
                "crane": crane,
                "reason": reason,
                "actor": "Lead2310S41",
                "event_date": "2027-01-11",
            },
        )

    def test_crane_typo_corrected_approval_resets(self) -> None:
        status, _ = self.post(
            "/sites",
            {
                "name": "Alpha2310S41",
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
        self.record("LP-2310S41A", "TC-2310S41A-9")
        self.record("LP-2310S41B", "TC-2310S41B")
        status, _ = self.post(
            "/lifts/1",
            {
                "form": "approve",
                "approved_by": "Dana2310S41",
                "approved_date": "2027-01-10",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("75.00% of chart", body)
        self.assertIn("TC-2310S41A-9", body)
        self.assertIn("approved by Dana2310S41", body)

        for crane, reason, needle in (
            ("", "crane mistyped", "crane is empty"),
            ("TC-2310S41A-9", "crane mistyped", "unchanged"),
            ("TC-2310S41A-8", "", "reason is empty"),
            ("TC-2310S41B", "crane mistyped", "LP-2310S41B"),
        ):
            _status, body = self.correct(crane, reason)
            self.assertIn(needle, body, (crane, reason))
            standing = self.get("/lifts/1")
            self.assertIn("TC-2310S41A-9", standing)
            self.assertIn("approved by Dana2310S41", standing)

        status, _ = self.correct("TC-2310S41A-8")
        self.assertTrue(status.startswith(("200", "303")), status)
        body = self.get("/lifts/1")
        self.assertIn("TC-2310S41A-8", body)
        self.assertIn("75.00% of chart", body)
        self.assertIn("<b>critical</b>", body)
        self.assertIn("crane TC-2310S41A-9 -&gt; TC-2310S41A-8", body)
        self.assertIn("crane mistyped", body)
        # Approval given for the typed crane resets.
        self.assertNotIn("approved by Dana2310S41", body)
        csv_body = self.get("/lifts.csv")
        self.assertIn("TC-2310S41A-8", csv_body)
        self.assertIn("crane TC-2310S41A-9 -> TC-2310S41A-8", csv_body)


if __name__ == "__main__":
    unittest.main()
