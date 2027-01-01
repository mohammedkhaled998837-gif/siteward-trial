"""GFCI in-service date after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): an item
typed as entering service 2027-01-12 -- tomorrow, the usual
one-day typo -- has not entered service yet, so it must not count
as a live, never-tested item today with next due 2027-02-12
(in-service plus the entered 1 month). It is refused naming
in_service_date and today, nothing saved. The same item entering
service today, 2027-01-11, is accepted once, live and never
tested, next due 2027-01-11 plus 1 month = 2027-02-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ITEM_FORM = {
    "item_id": "GF-R2B",
    "site_id": "1",
    "location": "Gate cabin",
    "description": "GFCI receptacle, temp power",
    "protection_kind": "gfci",
    "fixed_not_exposed": "no",
    "competent_person": "Ana Tester",
    "test_interval_months": "1",
    "notes": "",
}


class GfciInServiceFutureReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "GFCI Site Reader2B",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-05",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_in_service_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/gfci", dict(ITEM_FORM, in_service_date="2027-01-12")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("in_service_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_items")[0][0], 0)

        status, _h, body = self.c.post(
            "/gfci", dict(ITEM_FORM, in_service_date="2027-01-11")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT item_id, in_service_date FROM gfci_items"),
            [("GF-R2B", "2027-01-11")],
        )
        status, _h, body = self.c.request("GET", "/gfci")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live items: 1", body)
        self.assertIn("never tested: 1", body)
        self.assertIn("2027-02-11", body)


if __name__ == "__main__":
    unittest.main()
