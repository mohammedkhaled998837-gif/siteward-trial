"""Fall-protection area or check restored after its site closed.

Hand calculation first (today 2027-01-11): Alpha0825E7 opened
2026-12-01. FA-A0825E7 opened 2027-01-09, interval 7 days,
live 1. Withdraw it, close Alpha0825E7 2027-01-08 (a withdrawn
area does not block closure), then restore: refused naming
Alpha0825E7 and 2027-01-08, live 0. Control Beta0825E7 opened
2026-12-01: FA-B0825E7 opened 2027-01-07, check FC-B0825E7
ready 2027-01-09, next due 2027-01-16 (2027-01-09 + 7 days).
Withdraw the check, close Beta0825E7 2027-01-08, restore the
check: refused naming Beta0825E7 and 2027-01-08, live checks
0, live areas 1. Withdraw FA-B0825E7 and restore it: opened
2027-01-07 is inside site life, so the restore stands and
live areas at Beta0825E7 stay 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FallRestoreSiteLifeWatchdog0825e7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0825E7", "Beta0825E7"):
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def area(self, area_id: str, site_id: str, opened: str) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": area_id,
                "site_id": site_id,
                "location": "Roof edge0825e7",
                "protection_system": "guardrail0825e7",
                "competent_person": "Mona0825E7",
                "check_interval_days": "7",
                "opened_date": opened,
                "notes": "",
            },
        )

    def transition(self, pk: int, form: str, check_pk: str = "") -> tuple[str, str]:
        fields = {
            "form": form,
            "reason": "entered twice0825e7",
            "actor": "Dana0825E7",
            "event_date": "2027-01-10",
        }
        if check_pk:
            fields["check_pk"] = check_pk
        status, _h, body = self.c.post(f"/fall-board/{pk}", fields)
        return str(status), str(body)

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e7"},
        )

    def test_restore_outside_site_life_refused(self) -> None:
        self.area("FA-A0825E7", "1", "2027-01-09")
        status, body = self.transition(1, "withdraw")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.close(1)
        status, body = self.transition(1, "restore")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0825E7", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE withdrawn=0"), [(0,)]
        )

        self.area("FA-B0825E7", "2", "2027-01-07")
        self.post_ok(
            "/fall-board/2/check",
            {
                "check_id": "FC-B0825E7",
                "checked_date": "2027-01-09",
                "checked_by": "Mona0825E7",
                "result": "ready",
                "findings": "",
            },
        )
        status, body = self.transition(2, "check_withdraw", check_pk="1")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.close(2)
        status, body = self.transition(2, "check_restore", check_pk="1")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Beta0825E7", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_area_checks WHERE withdrawn=0"),
            [(0,)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE site_id=2 AND withdrawn=0"),
            [(1,)],
        )

        status, body = self.transition(2, "withdraw")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.transition(2, "restore")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM fall_areas WHERE site_id=2 AND withdrawn=0"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
