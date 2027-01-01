"""GFCI overdue / do-not-use named on Today.

Hand expectation, written before running. Today 2027-01-11.
- GF-2346 in service 2026-10-09, interval 3 months, pass
  2026-10-09 -> due 2027-01-09, overdue 2 days.
- GF2-2346 in service 2026-12-01, interval 3, fail
  2027-01-10 (will not trip) -> do not use.
- GF3-2346 in service 2027-01-10, interval 3, pass
  2027-01-11 -> due 2027-04-11, absent from the card.
Today must name the first two until pass tests are recorded;
reopening the app keeps them; passes clear the card.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciMorningWd2346Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha",
                "opened_date": "2026-09-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, item_id, in_service):
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": "1",
                "location": "Gate cabin",
                "description": "GFCI receptacle, temp power",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Ana",
                "in_service_date": in_service,
                "test_interval_months": "3",
                "notes": "",
            },
        )

    def record(self, pk, when, result="pass", defect=""):
        self.post_ok(
            f"/gfci/{pk}",
            {
                "form": "test",
                "tested_date": when,
                "tested_by": "Ana",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": result,
                "defect": defect,
                "notes": "",
            },
        )

    def today(self):
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_overdue_and_failed_gfci_on_today_until_pass(self):
        self.add("GF-2346", "2026-10-09")
        self.add("GF2-2346", "2026-12-01")
        self.add("GF3-2346", "2027-01-10")
        self.record(1, "2026-10-09")
        self.record(2, "2027-01-10", "fail", "will not trip")
        self.record(3, "2027-01-11")

        body = self.today()
        self.assertIn("GFCI tests overdue or do not use", body)
        self.assertIn("GF-2346", body)
        self.assertIn("2027-01-09", body)
        self.assertIn("2 days", body)
        self.assertIn("GF2-2346", body)
        self.assertIn("do not use", body)
        self.assertIn("will not trip", body)
        self.assertNotIn("GF3-2346", body)

        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("GF-2346", self.today())

        self.record(1, "2027-01-11")
        self.record(2, "2027-01-11")
        body = self.today()
        self.assertNotIn("GF-2346", body)
        self.assertNotIn("GF2-2346", body)


if __name__ == "__main__":
    unittest.main()
