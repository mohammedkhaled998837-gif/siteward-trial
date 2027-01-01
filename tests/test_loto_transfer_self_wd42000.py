"""LOTO transfer to the respelled holder is a transfer to self.

Hand calculation first (today 2027-01-11): LO-42000 on Pump
P-42000, electrical, MCC disconnect, applied by "Mona 42000"
2027-01-11 08:00: still locked 1. Transfer at 12:00 to
"mona  42000" must be refused naming she already holds it;
holder stays "Mona 42000", still locked 1. Transfer to
"Omar 42000" stands: holder Omar, still locked 1. Release at
13:00 by "omar  42000": still locked 0 and no "not the person
who applied it" warning, because it is Omar.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class LotoTransferSelfWd42000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Energy Site42000",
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
        self.post_ok(
            "/loto",
            {
                "lock_id": "LO-42000",
                "site_id": "1",
                "equipment": "Pump P-42000",
                "energy_source": "electrical",
                "isolation_point": "MCC disconnect",
                "device_kind": "lock",
                "applied_by": "Mona 42000",
                "applied_at": "2027-01-11 08:00",
                "work_task": "Replace seal42000",
                "notes": "",
            },
        )
        self.pk = int(self.sql("SELECT id FROM loto_entries")[0][0])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def locked(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM loto_entries WHERE withdrawn=0 AND released_at=''"
            )[0][0]
        )

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def test_transfer_to_respelled_self_refused(self) -> None:
        self.assertEqual(self.locked(), 1)
        status, _h, body = self.c.post(
            f"/loto/{self.pk}",
            {
                "form": "transfer",
                "transferred_to": "mona  42000",
                "transferred_at": "2027-01-11 12:00",
                "reason": "shift handover42000",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("already holds LO-42000", body)
        self.assertEqual(
            self.sql("SELECT applied_by, correction_note FROM loto_entries"),
            [("Mona 42000", "")],
        )
        self.assertEqual(self.locked(), 1)

        self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "transfer",
                "transferred_to": "Omar 42000",
                "transferred_at": "2027-01-11 12:00",
                "reason": "shift handover42000",
            },
        )
        self.assertEqual(
            self.sql("SELECT applied_by FROM loto_entries"), [("Omar 42000",)]
        )
        self.assertEqual(self.locked(), 1)

        self.post_ok(
            f"/loto/{self.pk}",
            {
                "form": "release",
                "released_at": "2027-01-11 13:00",
                "released_by": "omar  42000",
            },
        )
        self.assertEqual(self.locked(), 0)
        status, _h, body = self.c.request("GET", f"/loto/{self.pk}")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertNotIn("not the person who applied it", body)


if __name__ == "__main__":
    unittest.main()
