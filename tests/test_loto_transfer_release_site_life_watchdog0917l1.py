"""LOTO transfer/release dated after the site closed (watchdog0917l1).

Hand calculation first (today 2027-01-11): Alpha0917L1 opened
2026-12-01, lock LO-0917L1 applied by Mona0917L1 at
2027-01-06 08:00 (still locked 1). Alpha0917L1 closes
2027-01-08. Transferring to Omar0917L1 at 2027-01-09 08:00 is
refused naming Alpha0917L1 and 2027-01-08; the holder stays
Mona0917L1 and still locked stays 1. Releasing at
2027-01-09 09:00 is refused the same way; released_at stays
empty. Releasing on the closure day, 2027-01-08 09:00, stands:
released 1, still locked 0. Beta0917L1 lock LO-0917L1B applied
2027-01-06, released 2027-01-09, withdrawn; Beta0917L1 closes
2027-01-08 and restoring it is refused naming Beta0917L1 and
2027-01-08, live stays 0. Gamma0917L1 lock LO-0917L1G applied
2027-01-06, released 2027-01-09 live; closing Gamma0917L1 on
2027-01-08 is refused naming the lockout release 2027-01-09 and
Gamma0917L1 stays open; closing on 2027-01-09 stands.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoTransferReleaseSiteLifeWatchdog0917l1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0917L1", "Beta0917L1", "Gamma0917L1"):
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

    def lock(self, lock_id: str, site_id: str) -> int:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": site_id,
                "equipment": "Pump0917L1",
                "energy_source": "electrical",
                "isolation_point": "MCC0917L1",
                "device_kind": "lock",
                "applied_by": "Mona0917L1",
                "applied_at": "2027-01-06 08:00",
                "work_task": "service0917L1",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM loto_entries WHERE lock_id='" + lock_id + "'")[0][
                0
            ]
        )

    def close(self, site_id: int, day: str) -> str:
        return self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": day, "closure_reason": "work finished0917L1"},
        )

    def test_transfer_and_release_after_closure_refused(self) -> None:
        pk = self.lock("LO-0917L1", "1")
        self.close(1, "2027-01-08")

        status, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "transfer",
                "transferred_to": "Omar0917L1",
                "transferred_at": "2027-01-09 08:00",
                "reason": "shift handover0917L1",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0917L1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT applied_by, released_at FROM loto_entries WHERE id=1"),
            [("Mona0917L1", "")],
        )

        status, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-09 09:00",
                "released_by": "Mona0917L1",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0917L1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries "
                "WHERE site_id=1 AND withdrawn=0 AND released_at=''"
            ),
            [(1,)],
        )

        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-08 09:00",
                "released_by": "Mona0917L1",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries "
                "WHERE site_id=1 AND withdrawn=0 AND released_at<>''"
            ),
            [(1,)],
        )

    def test_restore_and_closure_before_release_refused(self) -> None:
        pk = self.lock("LO-0917L1B", "2")
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-09 09:00",
                "released_by": "Mona0917L1",
            },
        )
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0917L1",
                "actor": "Dana0917L1",
                "event_date": "2027-01-10",
            },
        )
        self.close(2, "2027-01-08")
        status, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "register confirmed0917L1",
                "actor": "Dana0917L1",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Beta0917L1", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(0,)],
        )

        self.lock("LO-0917L1G", "3")
        gamma_pk = int(
            self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-0917L1G'")[0][0]
        )
        self.post_ok(
            f"/loto/{gamma_pk}",
            {
                "form": "release",
                "released_at": "2027-01-09 09:00",
                "released_by": "Mona0917L1",
            },
        )
        body = self.close(3, "2027-01-08")
        self.assertIn("lockout release", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=3"), [("",)])
        self.close(3, "2027-01-09")
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=3"),
            [("2027-01-09",)],
        )
