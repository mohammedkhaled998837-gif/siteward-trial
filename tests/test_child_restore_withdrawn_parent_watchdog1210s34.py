"""A fall check / GFCI test is not restored onto a withdrawn parent.

Hand calculation first (today 2027-01-11, site Alpha1210S34 opened
2026-12-01):
- Fall area FA-1210S34 opened 2027-01-04, interval 7 days: check
  FC-A1210S34 2027-01-05 ready, check FC-B1210S34 2027-01-09
  not_ready. Live checks 2, latest not ready, next due 2027-01-16
  (2027-01-09 + 7 days).
- Withdraw FC-B: live checks 1. Withdraw the area. Restoring FC-B
  while the area is withdrawn is refused naming FA-1210S34
  withdrawn; FC-B stays withdrawn, live checks still 1. Correcting
  FC-A's checked_by while the area is withdrawn is refused the
  same way; checked_by stays Dana1210S34.
- Restore the area: live checks still 1, latest ready 2027-01-05,
  next due 2027-01-12 (2027-01-05 + 7 days), not not-ready.
  Restoring FC-B on the live area stands: live checks 2, latest
  not ready again.
- GFCI item GF-1210S34 in service 2027-01-04, interval 1 month:
  trip test pass 2027-01-05, trip test fail 2027-01-09 defect
  "trip failed1210s34". Live tests 2, do not use.
- Withdraw the fail test: live tests 1. Withdraw the item.
  Restoring the fail test while the item is withdrawn is refused
  naming GF-1210S34 withdrawn; the test stays withdrawn, live
  tests still 1.
- Restore the item: live tests still 1, not do-not-use. Restoring
  the fail test on the live item stands: live tests 2, do not use
  again.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ChildRestoreWithdrawnParentWatchdog1210S34Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S34",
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

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], named: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        self.assertIn(named, str(body))
        self.assertIn("withdrawn", str(body))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def transition(self, path: str, form: str, **extra: str) -> dict[str, str]:
        fields = {
            "form": form,
            "reason": "entered in error1210s34",
            "actor": "Dana1210S34",
            "event_date": "2027-01-11",
        }
        fields.update(extra)
        return fields

    def test_fall_check_not_restored_or_corrected_on_withdrawn_area(self) -> None:
        self.post_ok(
            "/fall-board",
            {
                "area_id": "FA-1210S34",
                "site_id": "1",
                "location": "Roof edge1210s34",
                "protection_system": "guardrail system",
                "competent_person": "Dana1210S34",
                "check_interval_days": "7",
                "opened_date": "2027-01-04",
                "notes": "",
            },
        )
        area_pk = int(
            self.sql("SELECT id FROM fall_areas WHERE area_id='FA-1210S34'")[0][0]
        )
        for check_id, checked, result, findings in (
            ("FC-A1210S34", "2027-01-05", "ready", ""),
            ("FC-B1210S34", "2027-01-09", "not_ready", "rail missing1210s34"),
        ):
            self.post_ok(
                f"/fall-board/{area_pk}/check",
                {
                    "check_id": check_id,
                    "checked_date": checked,
                    "checked_by": "Dana1210S34",
                    "result": result,
                    "findings": findings,
                },
            )
        live = "SELECT COUNT(*) FROM fall_area_checks WHERE withdrawn=0"
        self.assertEqual(self.sql(live), [(2,)])
        check_a = str(
            self.sql("SELECT id FROM fall_area_checks WHERE check_id='FC-A1210S34'")[0][
                0
            ]
        )
        check_b = str(
            self.sql("SELECT id FROM fall_area_checks WHERE check_id='FC-B1210S34'")[0][
                0
            ]
        )
        self.post_ok(
            f"/fall-board/{area_pk}",
            self.transition("", "check_withdraw", check_pk=check_b),
        )
        self.assertEqual(self.sql(live), [(1,)])
        self.post_ok(f"/fall-board/{area_pk}", self.transition("", "withdraw"))

        self.post_refused(
            f"/fall-board/{area_pk}",
            self.transition("", "check_restore", check_pk=check_b),
            "FA-1210S34",
        )
        self.assertEqual(self.sql(live), [(1,)])
        self.post_refused(
            f"/fall-board/{area_pk}",
            self.transition(
                "",
                "check_correct",
                check_pk=check_a,
                checked_date="2027-01-05",
                checked_by="Sara1210S34",
                result="ready",
                findings="",
            ),
            "FA-1210S34",
        )
        self.assertEqual(
            self.sql(
                "SELECT checked_by FROM fall_area_checks WHERE check_id='FC-A1210S34'"
            ),
            [("Dana1210S34",)],
        )

        self.post_ok(f"/fall-board/{area_pk}", self.transition("", "restore"))
        self.assertEqual(self.sql(live), [(1,)])
        board = self.get_ok("/fall-board")
        self.assertIn("2027-01-12", board)
        self.assertIn("not ready: 0", board)

        self.post_ok(
            f"/fall-board/{area_pk}",
            self.transition("", "check_restore", check_pk=check_b),
        )
        self.assertEqual(self.sql(live), [(2,)])
        self.assertIn("not ready: 1", self.get_ok("/fall-board"))

    def test_gfci_test_not_restored_on_withdrawn_item(self) -> None:
        self.post_ok(
            "/gfci",
            {
                "item_id": "GF-1210S34",
                "site_id": "1",
                "location": "Gate cabin1210s34",
                "description": "GFCI receptacle1210s34",
                "protection_kind": "gfci",
                "fixed_not_exposed": "no",
                "competent_person": "Dana1210S34",
                "in_service_date": "2027-01-04",
                "test_interval_months": "1",
                "notes": "",
            },
        )
        item_pk = int(
            self.sql("SELECT id FROM gfci_items WHERE item_id='GF-1210S34'")[0][0]
        )
        for tested, result, defect in (
            ("2027-01-05", "pass", ""),
            ("2027-01-09", "fail", "trip failed1210s34"),
        ):
            self.post_ok(
                f"/gfci/{item_pk}",
                {
                    "form": "test",
                    "tested_date": tested,
                    "tested_by": "Dana1210S34",
                    "test_kind": "gfci_trip",
                    "trigger": "periodic",
                    "result": result,
                    "defect": defect,
                    "notes": "",
                },
            )
        live = "SELECT COUNT(*) FROM gfci_tests WHERE withdrawn=0"
        self.assertEqual(self.sql(live), [(2,)])
        self.assertIn("do not use: 1", self.get_ok("/gfci"))
        fail_pk = str(self.sql("SELECT id FROM gfci_tests WHERE result='fail'")[0][0])
        self.post_ok(
            f"/gfci/{item_pk}",
            self.transition("", "withdraw_test", test_id=fail_pk),
        )
        self.assertEqual(self.sql(live), [(1,)])
        self.post_ok(f"/gfci/{item_pk}", self.transition("", "withdraw"))

        self.post_refused(
            f"/gfci/{item_pk}",
            self.transition("", "restore_test", test_id=fail_pk),
            "GF-1210S34",
        )
        self.assertEqual(self.sql(live), [(1,)])

        self.post_ok(f"/gfci/{item_pk}", self.transition("", "restore"))
        self.assertEqual(self.sql(live), [(1,)])
        self.assertIn("do not use: 0", self.get_ok("/gfci"))

        self.post_ok(
            f"/gfci/{item_pk}",
            self.transition("", "restore_test", test_id=fail_pk),
        )
        self.assertEqual(self.sql(live), [(2,)])
        self.assertIn("do not use: 1", self.get_ok("/gfci"))


if __name__ == "__main__":
    unittest.main()
