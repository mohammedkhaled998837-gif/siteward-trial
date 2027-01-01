"""Withdrawn GFCI test restored beside its identical copy refused.

Hand calculation first (today 2027-01-11): Alpha1050S8 opened
2026-12-01. GF-1050S8 in service 2027-01-04, interval 1 month.
Pass test 2027-01-05 by Mona1050S8 (gfci_trip, periodic, notes
"trip ok1050S8"): standing 1, withdrawn 0. Withdraw it: standing
0, withdrawn 1. Re-record the identical test (a withdrawn test
does not block): standing 1, withdrawn 1. Restoring the withdrawn
original must be refused naming the standing test, so one trip
test never counts twice: standing stays 1, withdrawn stays 1.
Control: withdraw the re-recorded copy (standing 0, withdrawn 2),
then restoring the original stands: standing 1, withdrawn 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciRestoreIdenticalWatchdog1050s8Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S8",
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
                "item_id": "GF-1050S8",
                "site_id": "1",
                "location": "Gate cabin1050S8",
                "description": "GFCI receptacle1050S8",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Mona1050S8",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        self.pk = int(
            self.sql("SELECT id FROM gfci_items WHERE item_id='GF-1050S8'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def counts(self) -> tuple[int, int]:
        rows = self.sql(
            "SELECT withdrawn, COUNT(*) FROM gfci_tests "
            f"WHERE item_pk={self.pk} GROUP BY withdrawn"
        )
        by_flag = {int(flag): int(n) for flag, n in rows}
        return by_flag.get(0, 0), by_flag.get(1, 0)

    def record_test(self) -> int:
        self.post_ok(
            f"/gfci/{self.pk}",
            {
                "form": "test",
                "tested_date": "2027-01-05",
                "tested_by": "Mona1050S8",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "trip ok1050S8",
            },
        )
        return int(
            self.sql(
                "SELECT MAX(id) FROM gfci_tests "
                f"WHERE item_pk={self.pk} AND withdrawn=0"
            )[0][0]
        )

    def event(self, form: str, test_id: int) -> dict[str, str]:
        return {
            "form": form,
            "test_id": str(test_id),
            "reason": "entered twice1050S8",
            "actor": "Dana1050S8",
            "event_date": "2027-01-10",
        }

    def test_restore_beside_identical_standing_test_refused(self) -> None:
        original = self.record_test()
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok(f"/gfci/{self.pk}", self.event("withdraw_test", original))
        self.assertEqual(self.counts(), (0, 1))
        copy = self.record_test()
        self.assertNotEqual(copy, original)
        self.assertEqual(self.counts(), (1, 1))

        status, _h, body = self.c.post(
            f"/gfci/{self.pk}", self.event("restore_test", original)
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2027-01-05", body)
        self.assertIn("Mona1050S8", body)
        self.assertIn("twice", body)
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(
            self.sql(f"SELECT withdrawn FROM gfci_tests WHERE id={original}"),
            [(1,)],
        )

        self.post_ok(f"/gfci/{self.pk}", self.event("withdraw_test", copy))
        self.assertEqual(self.counts(), (0, 2))
        self.post_ok(f"/gfci/{self.pk}", self.event("restore_test", original))
        self.assertEqual(self.counts(), (1, 1))
        self.assertEqual(
            self.sql(f"SELECT withdrawn FROM gfci_tests WHERE id={original}"),
            [(0,)],
        )
        self.assertEqual(
            self.sql(f"SELECT withdrawn FROM gfci_tests WHERE id={copy}"),
            [(1,)],
        )
