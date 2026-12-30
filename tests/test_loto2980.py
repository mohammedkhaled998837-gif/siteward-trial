"""Lockout/tagout register: equipment, user-entered energy source,
lock/tag applied and released by whom/when, still-locked age.

Hand calculation first (today 2027-01-11):
- LO-2980 lock, Pump P-2980, electrical, MCC disconnect, applied
  Amal2980 08:00.
- LO2-2980 tag, Mixer M-2980, hydraulic, valve V2, applied
  Omar2980 09:30.
- LO3-2980 lock, Crane C-2980, electrical, breaker B3, applied
  Sara2980 07:00, released Sara2980 10:00.
- Check as of 12:00: still locked 2 (ages 240 and 150 minutes),
  released 1.
- Release LO-2980 at 12:30 by Nadia2980 (not the applier, named
  as such): still locked 1. Reopen with reason: still locked 2.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Loto2980Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Energy Site2980",
                "street_address": "1 Energy Way",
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

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "lock_id": "LO-2980",
            "site_id": "1",
            "equipment": "Pump P-2980",
            "energy_source": "electrical 480V as entered",
            "isolation_point": "MCC disconnect D1",
            "device_kind": "lock",
            "applied_by": "Amal2980",
            "applied_at": "2027-01-11 08:00",
            "work_task": "Replace seal2980",
            "notes": "",
        }
        fields.update(over)
        return fields

    def check(self, as_of: str) -> str:
        return self.post_ok("/loto", {"form": "check", "as_of": as_of})

    def test_register_still_locked_age_and_release(self) -> None:
        self.post_ok("/loto", self.entry())
        self.post_ok(
            "/loto",
            self.entry(
                lock_id="LO2-2980",
                equipment="Mixer M-2980",
                energy_source="=SUM(A1) hydraulic",
                isolation_point="Valve V2",
                device_kind="tag",
                applied_by="Omar2980",
                applied_at="2027-01-11 09:30",
            ),
        )
        self.post_ok(
            "/loto",
            self.entry(
                lock_id="LO3-2980",
                equipment="Crane C-2980",
                isolation_point="Breaker B3",
                applied_by="Sara2980",
                applied_at="2027-01-11 07:00",
            ),
        )
        crane_pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO3-2980'")[0][
            0
        ]
        self.post_ok(
            f"/loto/{crane_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 10:00",
                "released_by": "Sara2980",
            },
        )
        body = self.check("2027-01-11 12:00")
        self.assertIn("still locked: 2", body)
        self.assertIn("released: 1", body)
        self.assertIn("240 minutes", body)
        self.assertIn("150 minutes", body)
        self.assertIn("Pump P-2980", body)
        self.assertIn("Amal2980", body)

        # Refusals save nothing.
        self.post_refused("/loto", self.entry(lock_id="lo-2980"), "already recorded")
        self.post_refused(
            "/loto",
            self.entry(lock_id="LO9-2980", energy_source=""),
            "energy_source is empty",
        )
        self.post_refused(
            "/loto",
            self.entry(lock_id="LO8-2980", device_kind=""),
            "device_kind",
        )
        self.post_refused(
            "/loto",
            self.entry(lock_id="LO7-2980", applied_by="amal2980"),
            "already locked",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loto_entries"), [(3,)])

        pump_pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO-2980'")[0][0]
        self.post_refused(
            f"/loto/{pump_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 07:00",
                "released_by": "Amal2980",
            },
            "before applied_at",
        )
        self.post_ok(
            f"/loto/{pump_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 12:30",
                "released_by": "Nadia2980",
            },
        )
        self.assertIn("still locked: 1", self.check("2027-01-11 13:00"))
        detail = self.get_ok(f"/loto/{pump_pk}")
        self.assertIn("released by Nadia2980", detail)
        self.assertIn("not the person who applied", detail)

        self.post_ok(
            f"/loto/{pump_pk}",
            {
                "form": "reopen",
                "reason": "Release recorded in error2980",
                "actor": "Nadia2980",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("still locked: 2", self.check("2027-01-11 13:00"))

        mixer_pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO2-2980'")[0][
            0
        ]
        self.post_ok(
            f"/loto/{mixer_pk}",
            {
                "form": "withdraw",
                "reason": "Duplicate tag2980",
                "actor": "Omar2980",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("still locked: 1", self.check("2027-01-11 13:00"))
        self.post_ok(
            f"/loto/{mixer_pk}",
            {
                "form": "restore",
                "reason": "Tag was his2980",
                "actor": "Omar2980",
                "event_date": "2027-01-11",
            },
        )
        self.assertIn("still locked: 2", self.check("2027-01-11 13:00"))

        status, _h, body = self.c.request("GET", "/loto.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)  # header + 3 entries
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=SUM(A1) hydraulic", flat)
        self.assertIn("still locked", flat)
        self.assertIn("released", flat)


if __name__ == "__main__":
    unittest.main()
