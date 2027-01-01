"""Closing a site before a recorded visitor sign-out (watchdog0928m2).

Hand calculation first (today 2027-01-11): Alpha0928M2 opened
2026-12-01. Visitor V-0928M2 Nadia0928M2 entered 2027-01-09
08:00, expected out 2027-01-09 12:00, signed out 2027-01-10
11:00: live departed 1, on site 0. Closing Alpha0928M2 on
2027-01-09 would leave that sign-out dated after closure, so it
is refused naming 1 existing record, latest visitor sign-out
2027-01-10; closed_date stays empty. Closing on 2027-01-10, the
departure day itself, stands.

Restore door: Beta0928M2 opened 2026-12-01; V2-0928M2 entered
2027-01-09 08:00, signed out 2027-01-10 11:00, then withdrawn
(live 0). Closing Beta0928M2 on 2027-01-09 stands because a
withdrawn entry does not block closure. Restoring V2-0928M2 is
refused naming Beta0928M2 and closure 2027-01-09; the entry
stays withdrawn and live stays 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorSignOutStrandedWatchdog0928m2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha0928M2", "Beta0928M2"):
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
        for entry_id, site_id, person in (
            ("V-0928M2", "1", "Nadia0928M2"),
            ("V2-0928M2", "2", "Omar0928M2"),
        ):
            self.post_ok(
                "/visitors",
                {
                    "entry_id": entry_id,
                    "site_id": site_id,
                    "person_name": person,
                    "kind": "contractor",
                    "company": "Acme0928M2",
                    "host": "Mona0928M2",
                    "purpose": "Gate0928M2",
                    "entry_at": "2027-01-09 08:00",
                    "expected_departure": "2027-01-09 12:00",
                    "induction_confirmed": "yes",
                    "induction_by": "Omar0928M2",
                    "notes": "",
                },
            )
            self.post_ok(
                f"/visitors/{site_id}",
                {
                    "form": "sign_out",
                    "departed_at": "2027-01-10 11:00",
                    "actor": "Mona0928M2",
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

    def test_close_before_recorded_sign_out_refused_departure_day_stands(
        self,
    ) -> None:
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries "
                "WHERE withdrawn=0 AND departed_at<>''"
            ),
            [(2,)],
        )
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-09", "closure_reason": "done0928m2"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("visitor sign-out 2027-01-10", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-10", "closure_reason": "done0928m2"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-10",)],
        )

    def test_restore_departed_entry_after_closure_refused(self) -> None:
        self.post_ok(
            "/visitors/2",
            {
                "form": "withdraw",
                "reason": "duplicate0928m2",
                "actor": "Mona0928M2",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(
            self.sql("SELECT withdrawn FROM visitor_entries WHERE id=2"), [(1,)]
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-09", "closure_reason": "done0928m2"},
        )
        status, _h, body = self.c.post(
            "/visitors/2",
            {
                "form": "restore",
                "reason": "needed0928m2",
                "actor": "Mona0928M2",
                "event_date": "2027-01-11",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Beta0928M2", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM visitor_entries WHERE id=2"), [(1,)]
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries WHERE site_id=2 AND withdrawn=0"
            ),
            [(0,)],
        )


if __name__ == "__main__":
    unittest.main()
