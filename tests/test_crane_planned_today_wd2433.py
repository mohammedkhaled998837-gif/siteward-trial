"""A crane lift planned today is named on the morning list.

Hand calculation first (today 2027-01-11):
- CR-2433 at Alpha Yard, crane TC-1, planned 2027-01-11, load
  10 t on a 20 t chart = 50.00% of chart, neither completed
  nor withdrawn: it is today's lift, so Today names it as
  planned today with site, crane, and date, and reopening
  the app on the same database keeps it listed.
- CR-2434 planned 2027-01-12: not today, absent.
- CR-2435 planned 2027-01-10: 1 day past, in the past card.
- High wind postpones CR-2433 to 2027-01-12 with reason: it
  leaves Today on 2027-01-11 and is named planned today on
  2027-01-12.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CranePlannedTodayWd2433Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        conn = sqlite3.connect(self.db)
        self.site_id = str(
            conn.execute("SELECT id FROM sites WHERE name='Alpha Yard'").fetchone()[0]
        )
        conn.close()
        self.lift("CR-2433", "2027-01-11")
        self.lift("CR-2434", "2027-01-12", crane="TC-2")
        self.lift("CR-2435", "2027-01-10")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def lift(self, plan_id: str, planned_date: str, crane: str = "TC-1") -> None:
        status, _h, body = self.c.post(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": self.site_id,
                "crane": crane,
                "load_description": "steel bundle",
                "load_weight": "10",
                "weight_unit": "t",
                "weight_source": "maker plate",
                "radius": "12",
                "radius_unit": "m",
                "chart_capacity": "20",
                "critical_threshold_percent": "75",
                "operator": "Omar Adel",
                "planned_date": planned_date,
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

    def test_lift_planned_today_named_on_today(self) -> None:
        lifts = self.get_ok("/lifts")
        self.assertIn("CR-2433", lifts)
        self.assertIn("50.00%", lifts)

        today = self.get_ok("/")
        self.assertIn("Crane lifts planned today", today)
        self.assertIn("CR-2433", today)
        self.assertIn("Alpha Yard", today)
        self.assertIn("TC-1", today)
        self.assertIn("2027-01-11", today)
        self.assertNotIn("CR-2434", today)
        self.assertIn("Crane lifts past planned date", today)
        self.assertIn("CR-2435", today)
        self.assertIn("1 day past planned date", today)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("CR-2433", self.get_ok("/", reopened))

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM lift_plans WHERE plan_id='CR-2433'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "correct",
                "load_weight": "10",
                "chart_capacity": "20",
                "planned_date": "2027-01-12",
                "reason": "high wind, lift postponed",
                "actor": "Layla Mansour",
                "event_date": "2027-01-11",
            },
        )
        self.assertNotIn("CR-2433", self.get_ok("/"))
        detail = self.get_ok(f"/lifts/{pk}")
        self.assertIn("Planned: 2027-01-12", detail)
        self.assertIn("50.00%", detail)
        tomorrow = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 12)))
        today_tomorrow = self.get_ok("/", tomorrow)
        self.assertIn("Crane lifts planned today", today_tomorrow)
        self.assertIn("CR-2433", today_tomorrow)
        self.assertIn("CR-2434", today_tomorrow)


if __name__ == "__main__":
    unittest.main()
