"""LOTO transfer stranded by site closure (watchdog1540-site-15).

Hand calculation first (today 2027-01-11): Alpha1540S15 opened
2026-12-01, lock LO-1540S15 applied by Mona1540S15 at
2027-01-06 08:00 and transferred to Omar1540S15 at
2027-01-09 08:00, still locked 1. Closing Alpha1540S15 on
2027-01-08 would strand that standing transfer dated after
closure, so it is refused naming the lockout transfer
2027-01-09 and the site stays open; closing on 2027-01-09
stands. Beta1540S15 has the same lock dates; withdrawn, the
site closes 2027-01-08, and restoring the lock is refused
naming Beta1540S15 and 2027-01-08, live stays 0. Reopening
Beta1540S15 lets the restore stand, live 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoTransferStrandedClosure1540s15Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1540S15", "Beta1540S15"):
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

    def transferred_lock(self, lock_id: str, site_id: str) -> int:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": site_id,
                "equipment": "Pump1540S15",
                "energy_source": "electrical",
                "isolation_point": "MCC1540S15",
                "device_kind": "lock",
                "applied_by": "Mona1540S15",
                "applied_at": "2027-01-06 08:00",
                "work_task": "service1540S15",
                "notes": "",
            },
        )
        pk = int(
            self.sql("SELECT id FROM loto_entries WHERE lock_id='" + lock_id + "'")[0][
                0
            ]
        )
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "transfer",
                "transferred_to": "Omar1540S15",
                "transferred_at": "2027-01-09 08:00",
                "reason": "shift handover1540S15",
            },
        )
        return pk

    def close(self, site_id: int, day: str) -> str:
        return self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": day, "closure_reason": "work finished1540S15"},
        )

    def test_closing_before_standing_transfer_refused(self) -> None:
        self.transferred_lock("LO-1540S15", "1")
        body = self.close(1, "2027-01-08")
        self.assertIn("lockout transfer", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.close(1, "2027-01-09")
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-09",)],
        )

    def test_restore_transferred_after_closure_refused(self) -> None:
        pk = self.transferred_lock("LO-1540S15B", "2")
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice1540S15",
                "actor": "Dana1540S15",
                "event_date": "2027-01-10",
            },
        )
        self.close(2, "2027-01-08")
        status, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "register confirmed1540S15",
                "actor": "Dana1540S15",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Beta1540S15", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(0,)],
        )
        self.post_ok("/sites/2/reopen", {"reason": "work resumed1540S15"})
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "register confirmed1540S15",
                "actor": "Dana1540S15",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )
