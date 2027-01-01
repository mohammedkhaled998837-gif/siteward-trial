"""QUEUE job22: overdue emergency drill named on Today.

Hand expectation, written before running. Today 2027-01-11.
Alpha Yard drill DR-2356 held 2026-12-10 with entered cadence
30 days: next due 2027-01-09, overdue 2 days, named on Today
with site, last drill and due date; reopening keeps it.
Beta Yard drill DR2-2356 held 2027-01-05, cadence 30 days:
next due 2027-02-04, absent. Recording DR3-2356 at Alpha
Yard on 2027-01-11, cadence 30 days, next due 2027-02-10,
clears Alpha Yard only.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class DrillMorningWd2356Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        for name in ("Alpha Yard", "Beta Yard"):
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
        for pk, name in ((1, "Alpha"), (2, "Beta")):
            self.post_ok(
                "/emergency-card",
                {
                    "card_id": f"EC-{name}2356",
                    "site_id": str(pk),
                    "assembly_point": "Gate A",
                    "reporting_means": "radio2356",
                    "verified_date": "2027-01-10",
                    "verified_by": "Nadia2356",
                    "review_interval_days": "90",
                    "notes": "",
                },
            )
            self.post_ok(
                f"/emergency-card/{pk}",
                {
                    "form": "add_contact",
                    "contact_id": f"CT-{name}2356",
                    "person_name": f"Person {name}2356",
                    "role": "warden2356",
                    "phone": "0100-2356",
                    "duty_note": "",
                },
            )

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
                "conducted_by": "Mona",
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

    def test_overdue_drill_on_today_until_recorded(self):
        self.drill("DR-2356", 1, "2026-12-10")
        self.drill("DR2-2356", 2, "2027-01-05")

        body = self.today()
        self.assertIn("DR-2356", body)
        self.assertIn("Alpha Yard", body)
        self.assertIn("2026-12-10", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2 days overdue", body)
        self.assertNotIn("DR2-2356", body)
        self.assertNotIn("Beta Yard", body)

        body = self.today(self.client())
        self.assertIn("DR-2356", body)

        self.drill("DR3-2356", 1, "2027-01-11")
        body = self.today()
        self.assertNotIn("DR-2356", body)
        self.assertNotIn("DR2-2356", body)


if __name__ == "__main__":
    unittest.main()
