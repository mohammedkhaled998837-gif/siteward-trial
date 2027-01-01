"""Respelled LOTO holder is the same person (wd45100).

Hand calculation first (today 2027-01-11):
- LO-45100 on Pump P-45100 applied by "Mona 45100" 08:00:
  still locked 1.
- Transfer to "mona  45100" (double space) 09:00: same holder,
  refused naming she already holds LO-45100; applied_by stays
  "Mona 45100", no transfer note, still locked 1.
- Transfer to "Omar 45100" 09:00, shift change: stands, holder
  Omar 45100, still locked 1.
- Release 12:00 by "omar  45100": same person who holds it, so
  no "not the person who applied it" warning; still locked 0.
- Lock releaser board at 2027-01-11 13:00: that releaser live
  1, own 1, other 0.
- LO-45101 on Mixer applied "Sara 45100", released 12:30 by
  "Layla 45100": warning stands; board Layla live 1, own 0,
  other 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoHolderRespelledWd45100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Energy Site45100",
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

    def post(self, path: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(path, fields)
        return status, str(body)

    def lock(self, lock_id: str, equipment: str, applied_by: str) -> int:
        status, body = self.post(
            "/loto",
            {
                "lock_id": lock_id,
                "site_id": "1",
                "equipment": equipment,
                "energy_source": "electrical",
                "isolation_point": "MCC disconnect",
                "device_kind": "lock",
                "applied_by": applied_by,
                "applied_at": "2027-01-11 08:00",
                "work_task": "Replace seal45100",
                "notes": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        return int(
            self.sql(f"SELECT id FROM loto_entries WHERE lock_id='{lock_id}'")[0][0]
        )

    def test_respelled_holder_same_person(self) -> None:
        pk = self.lock("LO-45100", "Pump P-45100", "Mona 45100")

        # Transfer to the same holder respelled: refused.
        status, body = self.post(
            f"/loto/{pk}",
            {
                "form": "transfer",
                "transferred_to": "mona  45100",
                "transferred_at": "2027-01-11 09:00",
                "reason": "Shift change45100",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already holds LO-45100", body)
        self.assertEqual(
            self.sql("SELECT applied_by, correction_note FROM loto_entries"),
            [("Mona 45100", "")],
        )

        # Transfer to a different holder stands.
        status, body = self.post(
            f"/loto/{pk}",
            {
                "form": "transfer",
                "transferred_to": "Omar 45100",
                "transferred_at": "2027-01-11 09:00",
                "reason": "Shift change45100",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT applied_by FROM loto_entries"), [("Omar 45100",)]
        )

        # Released by the holder respelled: no false warning.
        status, body = self.post(
            f"/loto/{pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 12:00",
                "released_by": "omar  45100",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.request("GET", f"/loto/{pk}")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("released by omar  45100", body)
        self.assertNotIn("not the person who applied", body)

        # A different releaser still warns.
        pk2 = self.lock("LO-45101", "Mixer M-45100", "Sara 45100")
        status, body = self.post(
            f"/loto/{pk2}",
            {
                "form": "release",
                "released_at": "2027-01-11 12:30",
                "released_by": "Layla 45100",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.request("GET", f"/loto/{pk2}")
        self.assertIn("not the person who applied", body)

        # Releaser board: respelled own release counts own.
        status, _h, body = self.c.request(
            "GET", "/lock-releaser-board?as_of=2027-01-11+13%3A00"
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("omar  45100", body)
        self.assertIn("1 live · 1 own lock · 0 someone else's lock", body)
        self.assertIn("Layla 45100", body)
        self.assertIn("1 live · 0 own lock · 1 someone else's lock", body)


if __name__ == "__main__":
    unittest.main()
