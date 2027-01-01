"""LOTO entry restored outside site life (watchdog0808c1).

Hand calculation first (today 2027-01-11): Alpha0808 opened
2026-12-01, lock LO-A0808 applied by Mona0808 at 2027-01-09 08:00.
The entry is withdrawn, then Alpha0808 closes 2027-01-08 (a
withdrawn entry does not block closure). Restoring it is refused
naming Alpha0808 and 2027-01-08; it stays withdrawn and live locks
at Alpha0808 stay 0. Control: Beta0808 opened 2026-12-01, lock
LO-B0808 applied by Omar0808 at 2027-01-07 08:00; withdrawn,
Beta0808 closes 2027-01-08, restore stands (inside site life):
live locks at Beta0808 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoRestoreSiteLifeWatchdog0808c1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0808", "Beta0808"):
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

    def lock(self, lock_id: str, site_id: str, applied_at: str, applied_by: str) -> int:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": site_id,
                "equipment": "Pump0808",
                "energy_source": "electrical",
                "isolation_point": "MCC0808",
                "device_kind": "lock",
                "applied_by": applied_by,
                "applied_at": applied_at,
                "work_task": "service0808",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM loto_entries WHERE lock_id='" + lock_id + "'")[0][
                0
            ]
        )

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0808",
                "actor": "Dana0808",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0808"},
        )

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.lock("LO-A0808", "1", "2027-01-09 08:00", "Mona0808")
        self.withdraw(pk)
        self.close(1)
        status, _h, body = self.c.post(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "register confirmed0808",
                "actor": "Dana0808",
                "event_date": "2027-01-11",
            },
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0808", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )

        pk = self.lock("LO-B0808", "2", "2027-01-07 08:00", "Omar0808")
        self.withdraw(pk)
        self.close(2)
        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "restore",
                "reason": "register confirmed0808",
                "actor": "Dana0808",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
