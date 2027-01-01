"""Visitor sign-out dated after the site closed (watchdog0906j5).

Hand calculation first (today 2027-01-11): Alpha0906J5 opened
2026-12-01. Entry V-0906J5 Nadia0906J5 in 2027-01-06 08:00,
expected out 2027-01-06 12:00: live 1, on site 1, departed 0.
A site cannot close over a visitor still on site
(watchdog1016q3), so the entry is withdrawn (live 0),
Alpha0906J5 closes 2027-01-08, and the entry is restored:
dated 2027-01-06, inside the site's life, so restoring stands
and it is live and on site again (1, departed 0). Signing out
at 2027-01-09 11:00 (1 day after closure) is refused naming
Alpha0906J5 and 2027-01-08; departed_at stays empty and on
site stays 1. Signing out at 2027-01-08 16:00, the closure
day itself, stands: departed_at 2027-01-08 16:00, on site 0,
departed 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorSignOutSiteLifeWatchdog0906j5Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0906J5",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok(
            "/visitors",
            {
                "entry_id": "V-0906J5",
                "site_id": "1",
                "person_name": "Nadia0906J5",
                "kind": "contractor",
                "company": "Acme0906J5",
                "host": "Mona0906J5",
                "purpose": "Gate0906J5",
                "entry_at": "2027-01-06 08:00",
                "expected_departure": "2027-01-06 12:00",
                "induction_confirmed": "yes",
                "induction_by": "Omar0906J5",
                "notes": "",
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

    def post_303(self, path: str, fields: dict[str, str]) -> None:
        # A refusal page is also 200, so a step that must stand
        # (withdraw, close, restore) is asserted as a redirect,
        # never accepted on a 200.
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))

    def sign_out(self, departed_at: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/visitors/1",
            {"form": "sign_out", "departed_at": departed_at, "actor": "Mona0906J5"},
        )
        return str(status), str(body)

    def test_sign_out_after_site_closed_refused_closure_day_stands(self) -> None:
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries "
                "WHERE withdrawn=0 AND departed_at=''"
            ),
            [(1,)],
        )
        self.post_303(
            "/visitors/1",
            {
                "form": "withdraw",
                "reason": "entered twice0906j5",
                "actor": "Dana0906j5",
                "event_date": "2027-01-07",
            },
        )
        self.post_303(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0906j5"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1"),
            [("2027-01-08",)],
        )
        self.post_303(
            "/visitors/1",
            {
                "form": "restore",
                "reason": "roster confirmed0906j5",
                "actor": "Dana0906j5",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries "
                "WHERE withdrawn=0 AND departed_at=''"
            ),
            [(1,)],
        )
        status, body = self.sign_out("2027-01-09 11:00")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha0906J5", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(
            self.sql("SELECT departed_at FROM visitor_entries WHERE id=1"), [("",)]
        )
        status, body = self.sign_out("2027-01-08 16:00")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT departed_at FROM visitor_entries WHERE id=1"),
            [("2027-01-08 16:00",)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM visitor_entries "
                "WHERE withdrawn=0 AND departed_at<>''"
            ),
            [(1,)],
        )
