"""GFCI item/test restored outside site life refused by name.

Hand calculation first (today 2027-01-11): Alpha7572 opened
2026-12-01. GF-A7572 in service 2027-01-09, interval 1 month,
pass test 2027-01-10. Withdraw test then item, close Alpha7572
2027-01-08 (withdrawn item/test do not block closure). Restore
item refused naming Alpha7572 and 2027-01-08; item stays
withdrawn (live 0). Restore test refused the same way; test
stays withdrawn (standing tests 0). Control Beta7572 opened
2026-12-01: GF-B7572 in service 2027-01-06, pass test
2027-01-07; withdraw test then item, close Beta7572
2027-01-08, restore item and test stand (both dates inside
site life): live 1, standing tests 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class GfciRestoreSiteLifeWatchdog0757b2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha7572", "Beta7572"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def item(self, item_id: str, site_id: str, in_service: str) -> int:
        self.post_ok(
            "/gfci",
            {
                "item_id": item_id,
                "site_id": site_id,
                "location": f"Gate cabin{item_id}",
                "description": f"GFCI receptacle{item_id}",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Mona7572",
                "in_service_date": in_service,
                "test_interval_months": "1",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM gfci_items WHERE item_id='{item_id}'")[0][0]
        )

    def record_test(self, pk: int, tested: str) -> int:
        self.post_ok(
            f"/gfci/{pk}",
            {
                "form": "test",
                "tested_date": tested,
                "tested_by": "Mona7572",
                "test_kind": "gfci_trip",
                "trigger": "periodic",
                "result": "pass",
                "defect": "",
                "notes": "trip ok7572",
            },
        )
        return int(self.sql(f"SELECT id FROM gfci_tests WHERE item_pk={pk}")[0][0])

    def event(self, form: str, **extra: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "entered twice7572",
            "actor": "Dana7572",
            "event_date": "2027-01-10",
            **extra,
        }

    def test_restore_outside_site_life_refused(self) -> None:
        a = self.item("GF-A7572", "1", "2027-01-09")
        a_test = self.record_test(a, "2027-01-10")
        self.post_ok(f"/gfci/{a}", self.event("withdraw_test", test_id=str(a_test)))
        self.post_ok(f"/gfci/{a}", self.event("withdraw"))
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished7572"},
        )
        self.refused(f"/gfci/{a}", self.event("restore"), "Alpha7572", "2027-01-08")
        self.assertEqual(
            self.sql(f"SELECT withdrawn FROM gfci_items WHERE id={a}"), [(1,)]
        )
        self.refused(
            f"/gfci/{a}",
            self.event("restore_test", test_id=str(a_test)),
            "Alpha7572",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql(f"SELECT withdrawn FROM gfci_tests WHERE id={a_test}"),
            [(1,)],
        )

        b = self.item("GF-B7572", "2", "2027-01-06")
        b_test = self.record_test(b, "2027-01-07")
        self.post_ok(f"/gfci/{b}", self.event("withdraw_test", test_id=str(b_test)))
        self.post_ok(f"/gfci/{b}", self.event("withdraw"))
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished7572"},
        )
        self.post_ok(f"/gfci/{b}", self.event("restore"))
        self.post_ok(f"/gfci/{b}", self.event("restore_test", test_id=str(b_test)))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM gfci_items WHERE withdrawn=0"), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM gfci_tests WHERE withdrawn=0"), [(1,)]
        )


if __name__ == "__main__":
    unittest.main()
