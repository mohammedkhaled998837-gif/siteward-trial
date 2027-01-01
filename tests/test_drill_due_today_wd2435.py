"""Emergency drill due today named on Today.

Hand expectation, written before running. Today 2027-01-11.
- Alpha Yard2435 last drill DR-2435 on 2026-12-12, entered
  cadence 30 days: next due 2027-01-11, due today, named on
  Today; reopening keeps it.
- Beta Yard2435 last drill DR2-2435 on 2026-12-13, cadence 30:
  next due 2027-01-12, absent.
- Gamma Yard2435 last drill DR3-2435 on 2026-12-11, cadence 30:
  next due 2027-01-10, 1 day overdue, overdue card only.
Recording DR4-2435 at Alpha on 2027-01-11 clears Alpha only;
Gamma stays overdue.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillDueTodayWd2435Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        for name in ("Alpha Yard2435", "Beta Yard2435", "Gamma Yard2435"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.drill("DR-2435", 1, "2026-12-12")
        self.drill("DR2-2435", 2, "2026-12-13")
        self.drill("DR3-2435", 3, "2026-12-11")

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def drill(self, drill_id, site_id, when):
        self.post_ok(
            "/drills",
            {
                "drill_id": drill_id,
                "site_id": str(site_id),
                "drill_date": when,
                "kind": "fire",
                "conducted_by": "Mona2435",
                "scenario": "warehouse fire",
                "assembly_point": "Gate A",
                "evacuation_seconds": "180",
                "expected_headcount": "20",
                "accounted_headcount": "20",
                "cadence_days": "30",
                "notes": "",
            },
        )

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_drill_due_today_on_today_until_recorded(self):
        body = self.today()
        self.assertIn("Emergency drill due today", body)
        self.assertIn("DR-2435", body)
        self.assertIn("Alpha Yard2435", body)
        self.assertIn("2026-12-12", body)
        self.assertIn("due today", body)
        self.assertNotIn("DR2-2435", body)
        self.assertIn("Emergency drills overdue", body)
        self.assertIn("DR3-2435", body)
        self.assertIn("1 day overdue", body)

        body = self.today(self.client())
        self.assertIn("DR-2435", body)
        self.assertIn("due today", body)

        self.drill("DR4-2435", 1, "2027-01-11")
        body = self.today()
        self.assertNotIn("DR-2435", body)
        self.assertNotIn("DR2-2435", body)
        self.assertIn("DR3-2435", body)
        self.assertIn("1 day overdue", body)


if __name__ == "__main__":
    unittest.main()
