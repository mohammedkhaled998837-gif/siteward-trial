"""QUEUE job 26: a crane lift past its planned date stays named.

Hand calculation first (today 2027-01-11):
- CR-2338 at Alpha Yard, crane TC-1, planned 2027-01-09, load
  10 t on a 20 t chart = 50.00% of chart, never approved,
  completed, or withdrawn: 2027-01-11 minus 2027-01-09 = 2 days
  past its planned date. It must be named on Today (the morning
  list) with its site, crane, planned date, and the 2 days, and
  reopening the app on the same database must keep it listed --
  no timer or cleanup closes it.
- CR-2339 planned 2027-01-12: not past its date, not on the list.
- Withdrawing CR-2338 on its own screen (reason, actor, and
  event date recorded) is the outcome that removes it from
  Today; the lift register then reads it withdrawn.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CraneLiftMorningQ26Tests(unittest.TestCase):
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
        self.lift("CR-2338", "2027-01-09")
        self.lift("CR-2339", "2027-01-12")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-600:]))
        return str(body)

    def lift(self, plan_id: str, planned_date: str) -> None:
        status, _h, body = self.c.post(
            "/lifts",
            {
                "plan_id": plan_id,
                "site_id": self.site_id,
                "crane": "TC-1",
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

    def test_past_planned_lift_on_today_until_withdrawn(self) -> None:
        lifts = self.get_ok("/lifts")
        self.assertIn("CR-2338", lifts)
        self.assertIn("50.00%", lifts)

        today = self.get_ok("/")
        self.assertIn("Crane lifts past planned date", today)
        self.assertIn("CR-2338", today)
        self.assertIn("Alpha Yard", today)
        self.assertIn("TC-1", today)
        self.assertIn("2027-01-09", today)
        self.assertIn("2 days past planned date", today)
        self.assertNotIn("CR-2339", today)

        # Reopening the app on the same database keeps it listed.
        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        today_again = self.get_ok("/", reopened)
        self.assertIn("CR-2338", today_again)
        self.assertIn("2 days past planned date", today_again)

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM lift_plans WHERE plan_id='CR-2338'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/lifts/{pk}",
            {
                "form": "withdraw",
                "reason": "lift cancelled, load rescheduled",
                "actor": "Layla Mansour",
                "event_date": "2027-01-11",
            },
        )
        today_after = self.get_ok("/")
        self.assertNotIn("CR-2338", today_after)
        lifts_after = self.get_ok("/lifts")
        self.assertIn("withdrawn", lifts_after)


if __name__ == "__main__":
    unittest.main()
