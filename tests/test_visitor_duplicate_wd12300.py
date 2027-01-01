"""Identical live visitor entry under a new badge refused (wd12300).

Hand calculation first (today 2027-01-11): entry V-12300 for
Nadia12300 (contractor, Acme12300), host Mona12300, purpose
Gate12300, in 2027-01-10 08:00, expected out 12:00, induction
confirmed by Omar12300; sign out 11:00. Live entries 1, departed
1, on site 0. Resubmitting the identical visit under a new badge
V-12300B must be refused naming V-12300, with live/departed still
1/1: one visit is not counted twice after sign-out. A different
person, Layla12300, with the same times is accepted and signed
out: live 2, departed 2. After withdrawing V-12300, re-recording
the identical visit as V-12300D is accepted because a withdrawn
entry does not block; signing it out gives live 2, departed 2.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorDuplicateWd12300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Visitor Site12300",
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

    def create(self, **over: str) -> tuple[str, str]:
        fields = {
            "entry_id": "V-12300",
            "site_id": "1",
            "person_name": "Nadia12300",
            "kind": "contractor",
            "company": "Acme12300",
            "host": "Mona12300",
            "purpose": "Gate12300",
            "entry_at": "2027-01-10 08:00",
            "expected_departure": "2027-01-10 12:00",
            "induction_confirmed": "yes",
            "induction_by": "Omar12300",
            "notes": "",
        }
        fields.update(over)
        status, _h, body = self.c.post("/visitors", fields)
        return str(status), str(body)

    def pk(self, entry_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM visitor_entries WHERE entry_id='{entry_id}'")[0][
                0
            ]
        )

    def sign_out(self, entry_id: str) -> None:
        self.post_ok(
            f"/visitors/{self.pk(entry_id)}",
            {
                "form": "sign_out",
                "departed_at": "2027-01-10 11:00",
                "actor": "Mona12300",
            },
        )

    def counts(self) -> tuple[int, int, int]:
        row = self.sql(
            "SELECT SUM(withdrawn=0), "
            "SUM(withdrawn=0 AND departed_at<>''), "
            "SUM(withdrawn=0 AND departed_at='') FROM visitor_entries"
        )[0]
        return int(row[0]), int(row[1]), int(row[2])

    def test_identical_live_entry_refused_counts_stand(self) -> None:
        status, _body = self.create()
        self.assertTrue(status.startswith("303"), status)
        self.sign_out("V-12300")
        self.assertEqual(self.counts(), (1, 1, 0))

        status, body = self.create(entry_id="V-12300B")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("V-12300", body)
        self.assertEqual(self.counts(), (1, 1, 0))

        status, _body = self.create(entry_id="V-12300C", person_name="Layla12300")
        self.assertTrue(status.startswith("303"), status)
        self.sign_out("V-12300C")
        self.assertEqual(self.counts(), (2, 2, 0))

        self.post_ok(
            f"/visitors/{self.pk('V-12300')}",
            {
                "form": "withdraw",
                "reason": "entered twice12300",
                "actor": "Mona12300",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.counts(), (1, 1, 0))
        status, _body = self.create(entry_id="V-12300D")
        self.assertTrue(status.startswith("303"), status)
        self.sign_out("V-12300D")
        self.assertEqual(self.counts(), (2, 2, 0))


if __name__ == "__main__":
    unittest.main()
