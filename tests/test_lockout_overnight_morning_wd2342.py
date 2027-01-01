"""Lock left on overnight stays named on Today until released.

Hand expectation first (today 2027-01-11):
- LO-2342 lock, Pump P-2342, Alpha Yard, applied Sara Mansour
  2027-01-10 15:00. Next morning still locked; age at
  2027-01-11 08:00 is 17 hours = 1020 minutes. Today names it.
- LO2-2342 tag applied Omar Adel 2027-01-11 07:30 and released
  by Omar 09:00 (proper removal): still locked back to 1.
- LO-2342 released by Nadia (not Sara) 10:00: record names her
  as not the person who applied it, still locked 0, Today clear.
- Reopen with reason: still locked 1, Today names it again.
  Release by Sara 11:00 clears it for good.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LockoutOvernightMorningTests(unittest.TestCase):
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

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "lock_id": "LO-2342",
            "site_id": "1",
            "equipment": "Pump P-2342",
            "energy_source": "electrical",
            "isolation_point": "MCC disconnect",
            "device_kind": "lock",
            "applied_by": "Sara Mansour",
            "applied_at": "2027-01-10 15:00",
            "work_task": "Replace seal",
            "notes": "",
        }
        fields.update(over)
        return fields

    def check(self, as_of: str) -> str:
        return self.post_ok("/loto", {"form": "check", "as_of": as_of})

    def test_overnight_lock_named_on_today_until_released(self) -> None:
        self.post_ok("/loto", self.entry())
        self.post_ok(
            "/loto",
            self.entry(
                lock_id="LO2-2342",
                equipment="Mixer M-2342",
                energy_source="hydraulic",
                isolation_point="Valve V2",
                device_kind="tag",
                applied_by="Omar Adel",
                applied_at="2027-01-11 07:30",
            ),
        )
        home = self.get_ok("/")
        self.assertIn("LO-2342", home)
        self.assertIn("Pump P-2342", home)
        self.assertIn("Sara Mansour", home)
        self.assertIn("2027-01-10 15:00", home)
        body = self.check("2027-01-11 08:00")
        self.assertIn("still locked: 2", body)
        self.assertIn("1020 minutes", body)

        mixer_pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO2-2342'")[0][
            0
        ]
        self.post_ok(
            f"/loto/{mixer_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 09:00",
                "released_by": "Omar Adel",
            },
        )
        self.assertIn("still locked: 1", self.check("2027-01-11 09:30"))
        self.assertIn("LO-2342", self.get_ok("/"))

        pump_pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-2342'")[0][0]
        self.post_ok(
            f"/loto/{pump_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 10:00",
                "released_by": "Nadia",
            },
        )
        detail = self.get_ok(f"/loto/{pump_pk}")
        self.assertIn("released by Nadia", detail)
        self.assertIn("not the person who applied", detail)
        self.assertIn("still locked: 0", self.check("2027-01-11 10:30"))
        self.assertNotIn("LO-2342", self.get_ok("/"))

        self.post_ok(
            f"/loto/{pump_pk}",
            {
                "form": "reopen",
                "reason": "Release recorded in error",
                "actor": "Nadia",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("still locked: 1", self.check("2027-01-11 10:30"))
        self.assertIn("LO-2342", self.get_ok("/"))

        self.post_ok(
            f"/loto/{pump_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 11:00",
                "released_by": "Sara Mansour",
            },
        )
        self.assertIn("still locked: 0", self.check("2027-01-11 11:30"))
        self.assertNotIn("LO-2342", self.get_ok("/"))


if __name__ == "__main__":
    unittest.main()
