"""Respelled LOTO lock is the same lock, counts stand.

Hand calculation first (today 2027-01-11):
- "LO 35000" lock, Pump P-35000, electrical, MCC disconnect,
  applied "Mona 35000" 2027-01-11 08:00: still locked 1.
- Resubmit LO2-35000 with double spaces in equipment,
  isolation point and applied_by, energy upper-cased: refused
  naming LO 35000; still locked stays 1, rows stay 1.
- Lock ID respelled "LO  35000" on other equipment: refused
  naming the standing ID; rows stay 1.
- Different person "Omar 35000" on the same equipment
  LO3-35000: accepted (different people may each lock);
  still locked 2.
- Release Mona's lock at 12:30, re-record the respelled lock
  as LO4-35000: accepted (released does not block); still
  locked 2 (Omar + Mona again), total rows 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoRespelledWd35000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Energy Site35000",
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
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "lock_id": "LO 35000",
            "site_id": "1",
            "equipment": "Pump P-35000",
            "energy_source": "electrical",
            "isolation_point": "MCC disconnect",
            "device_kind": "lock",
            "applied_by": "Mona 35000",
            "applied_at": "2027-01-11 08:00",
            "work_task": "Replace seal35000",
            "notes": "",
        }
        fields.update(over)
        return fields

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return status, body

    def test_respelled_lock_refused_counts_stand(self) -> None:
        status, body = self.post("/loto", self.entry())
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE withdrawn=0 AND released_at=''"
            ),
            [(1,)],
        )

        # Same lock respelled: double spaces and upper case.
        status, body = self.post(
            "/loto",
            self.entry(
                lock_id="LO2-35000",
                equipment="Pump  P-35000",
                energy_source="ELECTRICAL",
                isolation_point="MCC  disconnect",
                applied_by="Mona  35000",
            ),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already locked", body)
        self.assertIn("LO 35000", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loto_entries"), [(1,)])

        # Lock ID itself respelled, everything else different.
        status, body = self.post(
            "/loto",
            self.entry(
                lock_id="LO  35000",
                equipment="Mixer M-35000",
                applied_by="Omar 35000",
            ),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loto_entries"), [(1,)])

        # A different person may lock the same equipment.
        status, body = self.post(
            "/loto",
            self.entry(lock_id="LO3-35000", applied_by="Omar 35000"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE withdrawn=0 AND released_at=''"
            ),
            [(2,)],
        )

        # Released does not block re-recording the respelled lock.
        mona_pk = self.sql("SELECT id FROM loto_entries WHERE lock_id='LO 35000'")[0][0]
        status, body = self.post(
            f"/loto/{mona_pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 12:30",
                "released_by": "Mona 35000",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.post(
            "/loto",
            self.entry(
                lock_id="LO4-35000",
                equipment="Pump  P-35000",
                applied_by="Mona  35000",
                applied_at="2027-01-11 13:00",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE withdrawn=0 AND released_at=''"
            ),
            [(2,)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM loto_entries"), [(3,)])


if __name__ == "__main__":
    unittest.main()
