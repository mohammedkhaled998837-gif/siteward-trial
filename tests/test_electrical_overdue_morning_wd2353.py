"""QUEUE job19: overdue electrical inspection named on Today.

Hand expectation, written before running. Today 2027-01-11.
EL-2353 distribution panel, entered interval 30 days, passed
2026-12-10: due 2027-01-09, overdue 2 days, named on Today
with site, location and due date until an inspection is
recorded; reopening the app keeps it.
EL2-2353 passed 2027-01-05: due 2027-02-04, absent.
EL3-2353 generator failed 2027-01-10, damaged cable:
do-not-use named on Today until a later pass.
Passing EL-2353 on 2027-01-11 (next due 2027-02-10) clears
only EL-2353; EL3-2353 stays named.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ElectricalMorningWd2353Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = self.client()
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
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

    def install(self, installation_id, kind, location):
        self.post_ok(
            "/electrical-board",
            {
                "installation_id": installation_id,
                "site_id": "1",
                "kind": kind,
                "location": location,
                "interval_days": "30",
                "interval_basis": "site electrical plan",
                "decided_by": "Mona",
                "in_service_date": "2026-12-01",
                "notes": "",
            },
        )

    def inspect(self, pk, inspection_id, when, result="pass", defect=""):
        self.post_ok(
            f"/electrical-board/{pk}",
            {
                "form": "inspect",
                "inspection_id": inspection_id,
                "inspected_date": when,
                "inspector": "Omar",
                "result": result,
                "defect": defect,
                "notes": "",
            },
        )

    def today(self, client=None):
        status, _h, body = (client or self.c).request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_overdue_electrical_on_today_until_inspection(self):
        self.install("EL-2353", "distribution_panel", "Block A riser")
        self.inspect(1, "EI-2353", "2026-12-10")
        self.install("EL2-2353", "distribution_panel", "Block B riser")
        self.inspect(2, "EI2-2353", "2027-01-05")
        self.install("EL3-2353", "generator", "Gate compound")
        self.inspect(3, "EI3-2353", "2027-01-10", "fail", "damaged cable")

        body = self.today()
        self.assertIn("EL-2353", body)
        self.assertIn("Alpha", body)
        self.assertIn("Block A riser", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("overdue", body)
        self.assertIn("EL3-2353", body)
        self.assertIn("do not use", body)
        self.assertNotIn("EL2-2353", body)

        body = self.today(self.client())
        self.assertIn("EL-2353", body)
        self.assertIn("EL3-2353", body)

        self.inspect(1, "EI4-2353", "2027-01-11")
        body = self.today()
        self.assertNotIn("EL-2353", body)
        self.assertIn("EL3-2353", body)


if __name__ == "__main__":
    unittest.main()
