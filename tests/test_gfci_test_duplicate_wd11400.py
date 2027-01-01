"""Identical live GFCI test resubmitted refused, counts stand.

Hand calculation first (today 2027-01-11):
- GF-11400 gfci, interval 1 month, in service 2027-01-04,
  trip test pass 2027-01-04 by Mona11400, notes trip-ok11400
  -> due 2027-02-04, live 1, never tested 0, tests 1.
- Resubmitting the same test (tester written mona11400) is
  refused naming GF-11400; tests stay 1, due stands.
- A different test the same day (notes reset-checked11400)
  is accepted: tests 2.
- Withdrawing that second test and re-recording it identical
  stands again: live tests 2 (withdrawn does not block).
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciTestDuplicateWd11400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Gate Site11400",
                "street_address": "1 Gate Way",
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
                "item_id": "GF-11400",
                "site_id": "1",
                "location": "Gate cabin11400",
                "description": "GFCI receptacle11400",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Mona11400",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM gfci_items WHERE item_id='GF-11400'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def record(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "test",
            "tested_date": "2027-01-04",
            "tested_by": "Mona11400",
            "test_kind": "gfci_trip",
            "trigger": "periodic",
            "result": "pass",
            "defect": "",
            "notes": "trip-ok11400",
        }
        fields.update(over)
        status, _h, body = self.c.post(f"/gfci/{self.pk}", fields)
        return status, str(body)

    def live_tests(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM gfci_tests WHERE item_pk=? AND withdrawn=0",
                (self.pk,),
            )[0][0]
        )

    def test_identical_live_test_refused_counts_stand(self) -> None:
        status, _body = self.record()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_tests(), 1)

        status, body = self.record(tested_by="mona11400")
        self.assertIn("GF-11400", body)
        self.assertIn("already", body)
        self.assertEqual(self.live_tests(), 1)

        status, _body = self.record(notes="reset-checked11400")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_tests(), 2)

        second = int(
            self.sql(
                "SELECT id FROM gfci_tests WHERE item_pk=? "
                "AND notes='reset-checked11400'",
                (self.pk,),
            )[0][0]
        )
        self.post_ok(
            f"/gfci/{self.pk}",
            {
                "form": "withdraw_test",
                "test_id": str(second),
                "reason": "entered twice11400",
                "actor": "Mona11400",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live_tests(), 1)
        status, _body = self.record(notes="reset-checked11400")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.live_tests(), 2)


if __name__ == "__main__":
    unittest.main()
