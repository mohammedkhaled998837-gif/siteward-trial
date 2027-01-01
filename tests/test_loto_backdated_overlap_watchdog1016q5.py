"""Backdated second lock inside a released lock's interval refused.

Hand calculation first (today 2027-01-11), site Alpha1016Q5:
- LO-A1016Q5 Mona1016Q5 Pump1016Q5 applied 2027-01-08 08:00,
  released 12:00: rows 1, still locked 0, released 1.
- LO-B1016Q5 respelled Mona/Pump applied 2027-01-08 10:00 overlaps
  LO-A [08:00, 12:00): refused naming LO-A1016Q5; rows 1, still 0.
- LO-C1016Q5 Mona applied 12:00 (touching): stands, rows 2,
  still 1; release 13:00, still 0.
- LO-D1016Q5 Omar1016Q5 applied 10:00: different person stands,
  rows 3, still 1; release 11:00, still 0.
- Withdraw LO-A and LO-C; LO-E1016Q5 Mona applied 09:00 stands
  (withdrawn blocks nothing), rows 4, still 1; release LO-E 11:00,
  still 0, released 2 (D, E), withdrawn 2. Restore LO-A [08:00,
  12:00) overlaps LO-E [09:00, 11:00): refused naming LO-E1016Q5,
  LO-A stays withdrawn, counts stand.
- Withdraw LO-E, restore LO-A and LO-C: stand; rows 4,
  withdrawn 1, still 0, released 3 (A, C, D).
- LO-F1016Q5 Mona applied 14:00 stands, rows 5, still 1. Reopen
  LO-C release: [12:00, open) overlaps LO-F [14:00, open), refused
  naming LO-F1016Q5; LO-C stays released, still 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoBackdatedOverlapWatchdog1016Q5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Alpha1016Q5",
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

    def counts(self) -> tuple[int, int, int, int]:
        row = self.sql(
            "SELECT COUNT(*), "
            "SUM(withdrawn=0 AND released_at=''), "
            "SUM(withdrawn=0 AND released_at<>''), "
            "SUM(withdrawn=1) FROM loto_entries"
        )[0]
        return tuple(int(v or 0) for v in row)  # type: ignore[return-value]

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "lock_id": "LO-A1016Q5",
            "site_id": "1",
            "equipment": "Pump1016Q5",
            "energy_source": "electrical",
            "isolation_point": "MCC1016Q5",
            "device_kind": "lock",
            "applied_by": "Mona1016Q5",
            "applied_at": "2027-01-08 08:00",
            "work_task": "Replace seal1016Q5",
            "notes": "",
        }
        fields.update(over)
        return fields

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return status, body

    def pk(self, lock_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM loto_entries WHERE lock_id='{lock_id}'")[0][0]
        )

    def release(self, lock_id: str, at: str, by: str) -> None:
        status, body = self.post(
            f"/loto/{self.pk(lock_id)}",
            {"form": "release", "released_at": at, "released_by": by},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))

    def transition(self, lock_id: str, form: str) -> tuple[str, str]:
        return self.post(
            f"/loto/{self.pk(lock_id)}",
            {
                "form": form,
                "reason": "paper log1016Q5",
                "actor": "Mona1016Q5",
                "event_date": "2027-01-09",
            },
        )

    def test_backdated_second_lock_refused_counts_stand(self) -> None:
        status, body = self.post("/loto", self.entry())
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.release("LO-A1016Q5", "2027-01-08 12:00", "Mona1016Q5")
        self.assertEqual(self.counts(), (1, 0, 1, 0))

        status, body = self.post(
            "/loto",
            self.entry(
                lock_id="LO-B1016Q5",
                equipment="Pump1016Q5 ",
                applied_by="mona1016q5",
                applied_at="2027-01-08 10:00",
            ),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("LO-A1016Q5", body)
        self.assertEqual(self.counts(), (1, 0, 1, 0))

        status, body = self.post(
            "/loto",
            self.entry(lock_id="LO-C1016Q5", applied_at="2027-01-08 12:00"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (2, 1, 1, 0))
        self.release("LO-C1016Q5", "2027-01-08 13:00", "Mona1016Q5")
        self.assertEqual(self.counts(), (2, 0, 2, 0))

        status, body = self.post(
            "/loto",
            self.entry(
                lock_id="LO-D1016Q5",
                applied_by="Omar1016Q5",
                applied_at="2027-01-08 10:00",
            ),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (3, 1, 2, 0))
        self.release("LO-D1016Q5", "2027-01-08 11:00", "Omar1016Q5")
        self.assertEqual(self.counts(), (3, 0, 3, 0))

        for lock_id in ("LO-A1016Q5", "LO-C1016Q5"):
            status, body = self.transition(lock_id, "withdraw")
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, body = self.post(
            "/loto",
            self.entry(lock_id="LO-E1016Q5", applied_at="2027-01-08 09:00"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (4, 1, 1, 2))
        self.release("LO-E1016Q5", "2027-01-08 11:00", "Mona1016Q5")
        self.assertEqual(self.counts(), (4, 0, 2, 2))

        status, body = self.transition("LO-A1016Q5", "restore")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("LO-E1016Q5", body)
        self.assertEqual(self.counts(), (4, 0, 2, 2))

        status, body = self.transition("LO-E1016Q5", "withdraw")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        for lock_id in ("LO-A1016Q5", "LO-C1016Q5"):
            status, body = self.transition(lock_id, "restore")
            self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (4, 0, 3, 1))

        status, body = self.post(
            "/loto",
            self.entry(lock_id="LO-F1016Q5", applied_at="2027-01-08 14:00"),
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (5, 1, 3, 1))

        status, body = self.transition("LO-C1016Q5", "reopen")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("LO-F1016Q5", body)
        self.assertEqual(self.counts(), (5, 1, 3, 1))


if __name__ == "__main__":
    unittest.main()
