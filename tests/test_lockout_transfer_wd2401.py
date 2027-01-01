"""Lock transferred at shift handover stays locked, holder named.

Hand expectation first (today 2027-01-11):
- LO-2401 lock, Pump P-2401, applied Sara Mansour
  2027-01-10 15:00. Age at 2027-01-11 08:00 is 17 hours
  = 1020 minutes; still locked 1, Today names Sara.
- Handover 2027-01-11 08:30 to Omar Adel with reason: still
  locked stays 1, Today/detail name Omar as holder with the
  Sara -> Omar history, age at 09:30 is 1110 minutes from
  the original applied time.
- Transfer to the same person is refused, nothing saved.
- Omar releases 10:00: own-lock release, no not-applier
  warning, still locked 0, Today clear. Transfer after
  release is refused.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LockoutTransferTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard",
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
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-2401",
                "site_id": "1",
                "equipment": "Pump P-2401",
                "energy_source": "electrical",
                "isolation_point": "MCC disconnect",
                "device_kind": "lock",
                "applied_by": "Sara Mansour",
                "applied_at": "2027-01-10 15:00",
                "work_task": "Replace seal",
                "notes": "",
            },
        )
        self.pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-2401'")[0][0]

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

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def check(self, as_of: str) -> str:
        return self.post_ok("/loto", {"form": "check", "as_of": as_of})

    def transfer(self, to: str, at: str) -> str:
        return self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "transfer",
                "transferred_to": to,
                "transferred_at": at,
                "reason": "Shift handover, work continues",
            },
        )

    def test_handover_transfer_keeps_lock_and_names_holder(self) -> None:
        body = self.check("2027-01-11 08:00")
        self.assertIn("still locked: 1", body)
        self.assertIn("1020 minutes", body)
        home = self.get_ok("/")
        self.assertIn("LO-2401", home)
        self.assertIn("Sara Mansour", home)

        refused = self.transfer("Sara Mansour", "2027-01-11 08:15")
        self.assertIn("already holds", refused)
        self.assertIn("Sara Mansour", self.get_ok(f"/loto/{self.pk}"))

        self.transfer("Omar Adel", "2027-01-11 08:30")
        body = self.check("2027-01-11 09:30")
        self.assertIn("still locked: 1", body)
        self.assertIn("1110 minutes", body)
        home = self.get_ok("/")
        self.assertIn("LO-2401", home)
        self.assertIn("Omar Adel", home)
        detail = self.get_ok(f"/loto/{self.pk}")
        self.assertIn("Omar Adel", detail)
        self.assertIn("Sara Mansour", detail)
        self.assertIn("2027-01-11 08:30", detail)

        self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 10:00",
                "released_by": "Omar Adel",
            },
        )
        detail = self.get_ok(f"/loto/{self.pk}")
        self.assertIn("released by Omar Adel", detail)
        self.assertNotIn("not the person who applied", detail)
        self.assertIn("still locked: 0", self.check("2027-01-11 10:30"))
        self.assertNotIn("LO-2401", self.get_ok("/"))

        refused = self.transfer("Nadia Adel", "2027-01-11 10:45")
        self.assertIn("already released", refused)


if __name__ == "__main__":
    unittest.main()
