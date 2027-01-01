"""Converted work whose action was withdrawn stays named on Today.

Hand first, today 2027-01-11, site Alpha1210S25 opened 2026-12-01:
- Hazard HZ-1210S25 reported 2027-01-08 (open 3 days), converted
  due 2027-01-20, then its action withdrawn: the hazard card names
  it again, open 3 days. Control HZ2-1210S25 converted with its
  action still open: absent. Restoring the withdrawn action
  clears HZ-1210S25 again.
- Exposure EX-1210S25 sampled 2027-01-06, measured 62 against
  entered limit 50 (124.00% of limit), converted, action
  withdrawn: the exposure card names it, 5 days ago. Control
  EX2-1210S25 converted, action open: absent.
- Drill DR-1210S25 held 2027-01-05, finding due 2027-01-10
  (1 day overdue), converted, action withdrawn: the overdue
  drill-findings card names it. Control finding due 2027-01-10
  converted, action open: absent.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ConvertedActionWithdrawnTodayWatchdog1210s25Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S25",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def today(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return str(body)

    def withdraw_action(self, action_id: int) -> None:
        self.post_ok(
            f"/actions/{action_id}/withdraw",
            {"reason": "Entered in error1210S25"},
        )

    def hazard(self, code: str, description: str) -> int:
        self.post_ok(
            "/hazards",
            {
                "report_id": code,
                "kind": "hazard",
                "site_id": "1",
                "reported_date": "2027-01-08",
                "reporter": "Sara1210S25",
                "location": "Deck edge1210S25",
                "description": description,
                "immediate_action": "",
            },
        )
        pk = int(self.sql("SELECT MAX(id) FROM hazard_reports")[0][0])
        self.post_ok(
            f"/hazards/{pk}/convert",
            {
                "title": f"Fix {description}",
                "owner": "Nadia1210S25",
                "due_date": "2027-01-20",
            },
        )
        return int(
            self.sql(f"SELECT action_id FROM hazard_reports WHERE id={pk}")[0][0]
        )

    def exposure(self, code: str, area: str) -> int:
        self.post_ok(
            "/exposure",
            {
                "sample_id": code,
                "site_id": "1",
                "agent": "Silica1210S25",
                "task_area": area,
                "sampled_date": "2027-01-06",
                "sampled_by": "Lab1210S25",
                "worker_or_area": "Saw operator1210S25",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "Entered limit1210S25",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        pk = int(self.sql("SELECT MAX(id) FROM exposure_samples")[0][0])
        self.post_ok(
            f"/exposure/{pk}",
            {
                "form": "convert",
                "title": f"Control {area}",
                "owner": "Mona1210S25",
                "due_date": "2027-01-20",
            },
        )
        return int(
            self.sql(f"SELECT action_id FROM exposure_samples WHERE id={pk}")[0][0]
        )

    def test_withdrawn_converted_action_names_source_on_today(self) -> None:
        hazard_action = self.hazard("HZ-1210S25", "Unguarded edge1210S25")
        self.hazard("HZ2-1210S25", "Open control1210S25")
        exposure_action = self.exposure("EX-1210S25", "Cutting bay1210S25")
        self.exposure("EX2-1210S25", "Mixing bay1210S25")

        self.post_ok(
            "/drills",
            {
                "drill_id": "DR-1210S25",
                "site_id": "1",
                "drill_date": "2027-01-05",
                "kind": "fire",
                "conducted_by": "Mona1210S25",
                "scenario": "warehouse fire1210S25",
                "assembly_point": "Gate A1210S25",
                "evacuation_seconds": "180",
                "expected_headcount": "20",
                "accounted_headcount": "20",
                "cadence_days": "90",
                "notes": "",
            },
        )
        for text, owner in (
            ("Stair light1210S25", "Sara1210S25"),
            ("Rail paint1210S25", "Omar1210S25"),
        ):
            self.post_ok(
                "/drills/1",
                {
                    "form": "finding",
                    "finding": text,
                    "owner": owner,
                    "due_date": "2027-01-10",
                },
            )
            finding_id = int(self.sql("SELECT MAX(id) FROM drill_findings")[0][0])
            self.post_ok(
                "/drills/1",
                {
                    "form": "convert",
                    "finding_id": str(finding_id),
                    "title": f"Work for {owner}",
                    "owner": owner,
                    "due_date": "2027-01-10",
                },
            )
        drill_action = int(
            self.sql(
                "SELECT action_id FROM drill_findings "
                "WHERE finding='Stair light1210S25'"
            )[0][0]
        )

        # All converted with open actions: none named in source cards.
        body = self.today()
        self.assertNotIn("Unguarded edge1210S25", body)
        self.assertNotIn("EX-1210S25", body)
        self.assertNotIn("Stair light1210S25", body)

        self.withdraw_action(hazard_action)
        self.withdraw_action(exposure_action)
        self.withdraw_action(drill_action)

        body = self.today()
        self.assertIn("HZ-1210S25", body)
        self.assertIn("Unguarded edge1210S25", body)
        self.assertIn("open 3 days", body)
        self.assertNotIn("Open control1210S25", body)
        self.assertIn("EX-1210S25", body)
        self.assertIn("124.00% of limit", body)
        self.assertIn("5 days ago", body)
        self.assertNotIn("EX2-1210S25", body)
        self.assertIn("Stair light1210S25", body)
        self.assertIn("1 day overdue", body)
        self.assertNotIn("Rail paint1210S25", body)

        # Restoring the hazard action carries the work again.
        self.post_ok(f"/actions/{hazard_action}/restore", {"reason": "Real work"})
        body = self.today()
        self.assertNotIn("Unguarded edge1210S25", body)
        self.assertIn("EX-1210S25", body)
        self.assertIn("Stair light1210S25", body)


if __name__ == "__main__":
    unittest.main()
