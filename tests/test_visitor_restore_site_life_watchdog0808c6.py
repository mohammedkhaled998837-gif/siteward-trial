"""Visitor entry restored outside site life (watchdog0808c6).

Hand calculation first (today 2027-01-11): Alpha0808c6 opened
2026-12-01, entry V-A0808c6 Nadia0808c6 in 2027-01-09 08:00,
expected out 12:00, signed out 11:00: live 1, departed 1, on
site 0. Withdrawn, then Alpha0808c6 closes 2027-01-08 (a
withdrawn entry does not block closure). Restoring it is refused
naming Alpha0808c6 and 2027-01-08; it stays withdrawn and live
entries at Alpha0808c6 stay 0. Control: Beta0808c6 opened
2026-12-01, entry V-B0808c6 Layla0808c6 in 2027-01-07 08:00,
signed out 11:00; withdrawn, Beta0808c6 closes 2027-01-08,
restore stands (inside site life): live entries at Beta0808c6
= 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorRestoreSiteLifeWatchdog0808c6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0808c6", "Beta0808c6"):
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

    def entry(self, entry_id: str, site_id: str, person: str, day: str) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": site_id,
                "person_name": person,
                "kind": "contractor",
                "company": "Acme0808c6",
                "host": "Mona0808c6",
                "purpose": "Gate0808c6",
                "entry_at": f"{day} 08:00",
                "expected_departure": f"{day} 12:00",
                "induction_confirmed": "yes",
                "induction_by": "Omar0808c6",
                "notes": "",
            },
        )
        pk = int(
            self.sql(
                "SELECT id FROM visitor_entries WHERE entry_id='" + entry_id + "'"
            )[0][0]
        )
        self.post_ok(
            f"/visitors/{pk}",
            {"form": "sign_out", "departed_at": f"{day} 11:00", "actor": "Mona0808c6"},
        )
        return pk

    def withdraw(self, pk: int) -> None:
        self.post_ok(
            f"/visitors/{pk}",
            {
                "form": "withdraw",
                "reason": "entered twice0808c6",
                "actor": "Dana0808c6",
                "event_date": "2027-01-10",
            },
        )

    def close(self, site_id: int) -> None:
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0808c6"},
        )

    def restore(self, pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/visitors/{pk}",
            {
                "form": "restore",
                "reason": "roster confirmed0808c6",
                "actor": "Dana0808c6",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_restore_outside_site_life_refused_inside_stands(self) -> None:
        pk = self.entry("V-A0808c6", "1", "Nadia0808c6", "2027-01-09")
        self.withdraw(pk)
        self.close(1)
        status, body = self.restore(pk)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Alpha0808c6", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries WHERE site_id=1 AND withdrawn=0"
            ),
            [(0,)],
        )

        pk = self.entry("V-B0808c6", "2", "Layla0808c6", "2027-01-07")
        self.withdraw(pk)
        self.close(2)
        status, body = self.restore(pk)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
