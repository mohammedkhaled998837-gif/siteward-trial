"""Identical standing GFCI test resubmitted refused (wd13000).

Hand calculation first (today 2027-01-11): GF-13000 in service
2027-01-04, interval 1 month, trip test 2027-01-04 by Mona13000,
first_use, pass, notes "trip ok13000": standing tests 1, next
due 2027-02-04, live 1, never tested 0. Resubmitting the
identical test (tester typed " mona13000 ") must be refused
naming the standing test and standing stays 1. A different test
the same day by Omar13000 is accepted: standing 2. After
withdrawing the first test, re-recording the identical test is
accepted because a withdrawn test does not block: standing 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciTestDuplicateWd13000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Week Site13000",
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
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-13000",
                "site_id": "1",
                "location": "Gate cabin13000",
                "description": "GFCI receptacle13000",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Mona13000",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM gfci_items WHERE item_id='GF-13000'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def standing(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM gfci_tests WHERE item_pk=? AND withdrawn=0",
                (self.pk,),
            )[0][0]
        )

    def record(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "test",
            "tested_date": "2027-01-04",
            "tested_by": "Mona13000",
            "test_kind": "gfci_trip",
            "trigger": "first_use",
            "result": "pass",
            "defect": "",
            "notes": "trip ok13000",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/gfci/{self.pk}", fields)
        return status, str(body)

    def test_identical_standing_test_refused_counts_stand(self) -> None:
        status, _body = self.record()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 1)
        _s, _h, page = self.c.request("GET", "/gfci")
        self.assertIn("2027-02-04", str(page))
        self.assertIn("never tested: 0", str(page))

        status, body = self.record(tested_by=" mona13000 ")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Mona13000", body)
        self.assertIn("2027-01-04", body)
        self.assertEqual(self.standing(), 1)

        status, _body = self.record(tested_by="Omar13000")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)

        first = int(
            self.sql(
                "SELECT id FROM gfci_tests WHERE item_pk=? ORDER BY id",
                (self.pk,),
            )[0][0]
        )
        self.post_ok(
            f"/gfci/{self.pk}",
            {
                "form": "withdraw_test",
                "test_id": str(first),
                "reason": "entered twice13000",
                "actor": "Mona13000",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.standing(), 1)
        status, _body = self.record()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.standing(), 2)


if __name__ == "__main__":
    unittest.main()
