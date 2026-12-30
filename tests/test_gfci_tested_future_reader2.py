"""GFCI test dated after today is refused by name.

Hand expectation first (today 2027-01-11, month closing): item
GF-R2 entered service 2027-01-04, interval 1 month, and failed
its trip test 2027-01-10 with a defect named, so it is do not
use. A passing retest typed 2027-01-12 -- tomorrow, the usual
one-day typo -- records a test nobody has run yet and would
clear do-not-use today. It must be refused naming tested_date
and today, nothing saved, item still do not use. The same pass
dated today, 2027-01-11, is accepted, stored once, and next
due is 2027-01-11 plus 1 month = 2027-02-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

TEST_FORM = {
    "form": "test",
    "tested_by": "Ana Tester",
    "test_kind": "gfci_trip",
    "trigger": "after_repair",
    "result": "pass",
    "defect": "",
    "notes": "",
}


class GfciTestedFutureReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "GFCI Site Reader2",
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
        status, _h, body = self.c.post(
            "/gfci",
            {
                "item_id": "GF-R2",
                "site_id": "1",
                "location": "Gate cabin",
                "description": "GFCI receptacle, temp power",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Ana Tester",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post(
            "/gfci/1",
            dict(
                TEST_FORM,
                tested_date="2027-01-10",
                trigger="periodic",
                result="fail",
                defect="does not trip",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def test_tomorrow_pass_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/gfci/1", dict(TEST_FORM, tested_date="2027-01-12")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("tested_date", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM gfci_tests")[0][0], 1)
        status, _h, body = self.c.request("GET", "/gfci")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("do not use: 1", body)

        status, _h, body = self.c.post(
            "/gfci/1", dict(TEST_FORM, tested_date="2027-01-11")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT tested_date, result FROM gfci_tests ORDER BY id"),
            [("2027-01-10", "fail"), ("2027-01-11", "pass")],
        )
        status, _h, body = self.c.request("GET", "/gfci")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("do not use: 0", body)
        self.assertIn("2027-02-11", body)


if __name__ == "__main__":
    unittest.main()
