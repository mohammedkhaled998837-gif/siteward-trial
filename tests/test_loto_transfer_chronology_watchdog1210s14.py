"""Lockout handover chronology (watchdog1210-site-14).

Hand expectation first (today 2027-01-11, site Alpha1210S14
opened 2026-12-01):
- LO-1210S14 applied Sara1210S14 2027-01-11 06:00, transferred
  to Omar1210S14 at 14:00: holder Omar1210S14, still locked 1.
- A second transfer to Nadia1210S14 at 10:00, four hours before
  the standing handover, is refused naming both moments; the
  holder stays Omar1210S14.
- A release by Omar1210S14 at 12:00, two hours before he
  received the lock, is refused naming both moments; still
  locked 1, nothing released.
- Release at 14:00, the handover moment itself, stands; still
  locked 0.
- Control LO-1210S14B: transfer at 14:00 then another transfer
  at the same 14:00 stands, holder Nadia1210S14.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoTransferChronologyTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S14",
                "street_address": "1 Way",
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

    def add_lock(self, lock_id: str, equipment: str) -> int:
        self.post_ok(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": "1",
                "equipment": equipment,
                "energy_source": "electrical",
                "isolation_point": "MCC disconnect",
                "device_kind": "lock",
                "applied_by": "Sara1210S14",
                "applied_at": "2027-01-11 06:00",
                "work_task": "Replace seal",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM loto_entries WHERE lock_id='{lock_id}'")[0][0]
        )

    def transfer(self, pk: int, to: str, at: str) -> str:
        return self.post_ok(
            f"/loto/{pk}",
            {
                "form": "transfer",
                "transferred_to": to,
                "transferred_at": at,
                "reason": "Shift handover, work continues",
            },
        )

    def holder(self, pk: int) -> tuple[Any, ...]:
        return self.sql(
            "SELECT applied_by, released_at, released_by "
            f"FROM loto_entries WHERE id={pk}"
        )[0]

    def test_transfer_and_release_before_standing_handover_refused(self) -> None:
        pk = self.add_lock("LO-1210S14", "Pump1210S14")
        self.transfer(pk, "Omar1210S14", "2027-01-11 14:00")
        self.assertEqual(self.holder(pk), ("Omar1210S14", "", ""))

        refused = self.transfer(pk, "Nadia1210S14", "2027-01-11 10:00")
        self.assertIn("2027-01-11 10:00", refused)
        self.assertIn("2027-01-11 14:00", refused)
        self.assertEqual(self.holder(pk), ("Omar1210S14", "", ""))

        refused = self.post_ok(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 12:00",
                "released_by": "Omar1210S14",
            },
        )
        self.assertIn("2027-01-11 12:00", refused)
        self.assertIn("2027-01-11 14:00", refused)
        self.assertEqual(self.holder(pk), ("Omar1210S14", "", ""))

        self.post_ok(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 14:00",
                "released_by": "Omar1210S14",
            },
        )
        self.assertEqual(
            self.holder(pk), ("Omar1210S14", "2027-01-11 14:00", "Omar1210S14")
        )

        control = self.add_lock("LO-1210S14B", "Pump1210S14B")
        self.transfer(control, "Omar1210S14", "2027-01-11 14:00")
        self.transfer(control, "Nadia1210S14", "2027-01-11 14:00")
        self.assertEqual(self.holder(control), ("Nadia1210S14", "", ""))


if __name__ == "__main__":
    unittest.main()
