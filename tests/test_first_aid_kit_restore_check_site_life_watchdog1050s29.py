"""Withdrawn first-aid kit restored reviving a post-closure check.

Hand calculation first (today 2027-01-11): Alpha1050S29 opened
2026-12-01, kit FA-1050S29 placed 2027-01-05, interval 7 days,
check 2027-01-09 complete by Mona1050S29 (next due 2027-01-16):
live kits 1, live checks 1. Withdraw the kit 2027-01-10: live
kits 0. Close Alpha1050S29 on 2027-01-08 stands (placed inside
site life, the Jan-09 check on a withdrawn kit). Restoring the
kit is refused naming Alpha1050S29 and 2027-01-08; it stays
withdrawn, live kits 0. Withdraw the standing check and restore
again: stands, live kits 1, live checks 0. Control: Beta1050S29
opened 2026-12-01, FA-B1050S29 placed 2027-01-05, check
2027-01-08 complete (closure day itself); kit withdrawn,
Beta1050S29 closes 2027-01-08, restore stands: live kits 1,
live checks 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidKitRestoreCheckSiteLifeWatchdog1050s29Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1050S29", "Beta1050S29"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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

    def kit_with_check(
        self, kit_id: str, site_id: str, checked: str
    ) -> tuple[int, int]:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": site_id,
                "location": "Gate cabin1050s29",
                "contents": "bandages1050s29",
                "responsible": "Mona1050S29",
                "placed_date": "2027-01-05",
                "check_interval_days": "7",
                "notes": "",
            },
        )
        pk = int(
            self.sql("SELECT id FROM first_aid_kits WHERE kit_id='" + kit_id + "'")[0][
                0
            ]
        )
        self.post_ok(
            f"/first-aid/{pk}",
            {
                "form": "check",
                "checked_date": checked,
                "checked_by": "Mona1050S29",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        check_id = int(
            self.sql(f"SELECT id FROM first_aid_checks WHERE kit_pk={pk}")[0][0]
        )
        return pk, check_id

    def event(self, form: str, event_date: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "duplicate entry1050s29",
            "actor": "Dana1050S29",
            "event_date": event_date,
        }

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050s29"},
        )

    def live_kits(self, site_id: int) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT COUNT(*) FROM first_aid_kits "
            f"WHERE site_id={site_id} AND withdrawn=0"
        )

    def live_checks(self, pk: int) -> list[tuple[Any, ...]]:
        return self.sql(
            f"SELECT COUNT(*) FROM first_aid_checks WHERE kit_pk={pk} AND withdrawn=0"
        )

    def test_kit_restore_reviving_post_closure_check_refused(self) -> None:
        pk, check_id = self.kit_with_check("FA-1050S29", "1", "2027-01-09")
        self.assertEqual(self.live_kits(1), [(1,)])
        self.assertEqual(self.live_checks(pk), [(1,)])
        self.post_ok(f"/first-aid/{pk}", self.event("withdraw", "2027-01-10"))
        self.assertEqual(self.live_kits(1), [(0,)])
        self.close(1)
        status, _h, body = self.c.post(
            f"/first-aid/{pk}", self.event("restore", "2027-01-11")
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha1050S29", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.live_kits(1), [(0,)])
        # A withdrawn check binds nothing: withdraw it and the
        # kit restore stands.
        fields = self.event("withdraw_check", "2027-01-11")
        fields["check_id"] = str(check_id)
        self.post_ok(f"/first-aid/{pk}", fields)
        self.post_ok(f"/first-aid/{pk}", self.event("restore", "2027-01-11"))
        self.assertEqual(self.live_kits(1), [(1,)])
        self.assertEqual(self.live_checks(pk), [(0,)])

        pk, _check_id = self.kit_with_check("FA-B1050S29", "2", "2027-01-08")
        self.post_ok(f"/first-aid/{pk}", self.event("withdraw", "2027-01-10"))
        self.close(2)
        self.post_ok(f"/first-aid/{pk}", self.event("restore", "2027-01-11"))
        self.assertEqual(self.live_kits(2), [(1,)])
        self.assertEqual(self.live_checks(pk), [(1,)])


if __name__ == "__main__":
    unittest.main()
