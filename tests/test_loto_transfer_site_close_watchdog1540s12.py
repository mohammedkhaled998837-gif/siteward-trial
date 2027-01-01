"""Closing a site before a standing lockout transfer (watchdog1540s12).

Hand calculation first (today 2027-01-11): Alpha1540S12 opened
2026-12-01, lock LO-1540S12 applied by Mona1540S12 at
2027-01-06 08:00 and transferred to Omar1540S12 at
2027-01-09 08:00, still locked (1). Recording that transfer dated
after a closure is refused, so closing Alpha1540S12 on
2027-01-08 must be refused naming the lockout transfer
2027-01-09, and the site stays open. Closing on 2027-01-09, the
transfer day itself, stands. Beta1540S12 lock LO-1540S12B applied
2027-01-06, transferred 2027-01-09, then withdrawn; closing
Beta1540S12 on 2027-01-08 stands, because a withdrawn lock is not
a standing record; restoring it afterwards is refused naming
Beta1540S12 and 2027-01-08, and live stays 0, so the transfer
never stands after closure either way round.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoTransferSiteCloseWatchdog1540s12Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1540S12", "Beta1540S12"):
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
                "equipment": "Pump1540S12",
                "energy_source": "electrical",
                "isolation_point": "MCC1540S12",
                "device_kind": "lock",
                "applied_by": "Mona1540S12",
                "applied_at": "2027-01-06 08:00",
                "work_task": "service1540S12",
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
                "transferred_to": "Omar1540S12",
                "transferred_at": "2027-01-09 08:00",
                "reason": "shift handover1540S12",
            },
        )
        return pk

    def close(self, site_id: int, day: str) -> str:
        return self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": day, "closure_reason": "work finished1540S12"},
        )

    def test_close_before_standing_transfer_refused(self) -> None:
        self.transferred_lock("LO-1540S12", "1")
        self.assertEqual(
            self.sql("SELECT applied_by, transferred_at FROM loto_entries WHERE id=1"),
            [("Omar1540S12", "2027-01-09 08:00")],
        )
        body = self.close(1, "2027-01-08")
        self.assertIn("lockout transfer", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.close(1, "2027-01-09")
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-09",)],
        )

    def test_withdrawn_transfer_does_not_block_closure(self) -> None:
        pk = self.transferred_lock("LO-1540S12B", "2")
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice1540S12",
                "actor": "Dana1540S12",
                "event_date": "2027-01-10",
            },
        )
        self.close(2, "2027-01-08")
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-08",)],
        )
        status, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "register confirmed1540S12",
                "actor": "Dana1540S12",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Beta1540S12", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(0,)],
        )


if __name__ == "__main__":
    unittest.main()
