"""Electrical inspection due today named on Today.

Hand expectation, written before running. Today 2027-01-11,
entered interval 7 days for each installation.
EL-2439 passed 2027-01-04: due 2027-01-11, due today, not
overdue, named on Today until a pass is recorded.
EL2-2439 passed 2027-01-05: due 2027-01-12, absent.
EL3-2439 passed 2027-01-03: due 2027-01-10, overdue 1 day,
in the overdue card only.
Passing EL-2439 on 2027-01-11 clears only it; EL3 stays.
Reopening the app keeps the due-today name.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalDueTodayWd2439Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        self.post_ok(
            "/sites",
            {
                "name": "Alpha2439",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def client(self):
        return Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def install(self, installation_id, location):
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": installation_id,
                "site_id": "1",
                "kind": "distribution_panel",
                "location": location,
                "interval_days": "7",
                "interval_basis": "site electrical plan2439",
                "decided_by": "Mona2439",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )

    def inspect(self, pk, inspection_id, when):
        self.post_ok(
            f"/electrical-board/{pk}",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": when,
                "inspector": "Omar2439",
                "result": "pass",
                "defect": "",
                "notes": "",
            },
        )

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_due_today_named_until_pass(self):
        self.install("EL-2439", "Block A riser2439")
        self.inspect(1, "EI-2439", "2027-01-04")
        self.install("EL2-2439", "Block B riser2439")
        self.inspect(2, "EI2-2439", "2027-01-05")
        self.install("EL3-2439", "Block C riser2439")
        self.inspect(3, "EI3-2439", "2027-01-03")

        body = self.today()
        self.assertIn("Electrical inspections due today", body)
        self.assertIn("EL-2439", body)
        self.assertIn("Alpha2439", body)
        self.assertIn("Block A riser2439", body)
        self.assertIn("due today", body)
        self.assertIn("EL3-2439", body)
        self.assertNotIn("EL2-2439", body)
        # Overdue one is named once, in its own card.
        self.assertEqual(body.count("EL3-2439"), 1)

        body = self.today(self.client())
        self.assertIn("EL-2439", body)

        self.inspect(1, "EI4-2439", "2027-01-11")
        body = self.today()
        self.assertNotIn("EL-2439", body)
        self.assertIn("EL3-2439", body)


if __name__ == "__main__":
    unittest.main()
