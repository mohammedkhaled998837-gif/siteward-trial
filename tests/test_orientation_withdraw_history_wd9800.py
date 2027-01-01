"""Orientation session/attendee withdraw and restore stay named.

Hand calculation first (today 2027-01-11):
- Session SO-9800 on 2027-01-08; Amal9800 and Omar9800
  acknowledged, Sara9800 not: live 3, acknowledged 2, not 1,
  66.67%.
- Withdraw Sara9800 (entered twice9800, Mona9800): live 2,
  acknowledged 2, 100.00%. Restore (roster confirmed9800,
  Omar9800): live 3, 66.67% again, detail and CSV still name
  both events with reason and actor.
- Withdraw the session (session entered twice9800, Mona9800),
  restore it (only session9800, Omar9800): detail and CSV name
  both. Withdraw again (wrong company9800): withdrawn, all
  three session events named.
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


class OrientationWithdrawHistoryWd9800Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Orientation Site9800",
                "street_address": "1 Orientation Way",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def csv_rows(self) -> list[dict[str, str]]:
        body = self.get_ok("/subcontractor-orientation.csv")
        return list(csv.DictReader(io.StringIO(body)))

    def test_withdraw_restore_history_named(self) -> None:
        self.post_ok(
            "/subcontractor-orientation",
            {
                "session_id": "SO-9800",
                "site_id": "1",
                "company_name": "Steel9800 Ltd",
                "session_date": "2027-01-08",
                "presenter": "Nadia9800",
                "topics": "site rules, emergency assembly",
                "notes": "",
            },
        )
        pk = self.sql("SELECT id FROM sub_orientation_sessions")[0][0]
        for attendee_id, name, ack in (
            ("AT-9800-A", "Amal9800", "acknowledged"),
            ("AT-9800-O", "Omar9800", "acknowledged"),
            ("AT-9800-S", "Sara9800", "not_acknowledged"),
        ):
            self.post_ok(
                f"/subcontractor-orientation/{pk}",
                {
                    "form": "add_attendee",
                    "attendee_id": attendee_id,
                    "person_name": name,
                    "trade": "steel fixer",
                    "acknowledgement": ack,
                    "ack_date": "2027-01-08" if ack == "acknowledged" else "",
                    "ack_method": "signed sheet" if ack == "acknowledged" else "",
                },
            )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 3", detail)
        self.assertIn("acknowledged: 2", detail)
        self.assertIn("66.67%", detail)

        sara_pk = self.sql(
            "SELECT id FROM sub_orientation_attendees WHERE attendee_id='AT-9800-S'"
        )[0][0]
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{sara_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice9800",
                "actor": "Mona9800",
                "event_date": "2027-01-10",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 2", detail)
        self.assertIn("100.00%", detail)
        self.post_ok(
            f"/subcontractor-orientation/{pk}/attendee/{sara_pk}",
            {
                "form": "restore",
                "reason": "roster confirmed9800",
                "actor": "Omar9800",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("Live attendees: 3", detail)
        self.assertIn("66.67%", detail)
        self.assertIn("entered twice9800", detail)
        self.assertIn("Mona9800", detail)
        self.assertIn("roster confirmed9800", detail)
        rows = self.csv_rows()
        sara = next(r for r in rows if r["attendee_id"] == "AT-9800-S")
        self.assertIn("entered twice9800", sara["attendee_correction_note"])
        self.assertIn("roster confirmed9800", sara["attendee_correction_note"])

        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "withdraw",
                "reason": "session entered twice9800",
                "actor": "Mona9800",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "restore",
                "reason": "only session9800",
                "actor": "Omar9800",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        self.assertIn("session entered twice9800", detail)
        self.assertIn("only session9800", detail)
        rows = self.csv_rows()
        self.assertIn("session entered twice9800", rows[0]["session_correction_note"])
        self.assertIn("only session9800", rows[0]["session_correction_note"])

        self.post_ok(
            f"/subcontractor-orientation/{pk}",
            {
                "form": "withdraw",
                "reason": "wrong company9800",
                "actor": "Mona9800",
                "event_date": "2027-01-11",
            },
        )
        detail = self.get_ok(f"/subcontractor-orientation/{pk}")
        for needle in (
            "session entered twice9800",
            "only session9800",
            "wrong company9800",
        ):
            self.assertIn(needle, detail)
        rows = self.csv_rows()
        self.assertEqual(rows[0]["session_status"], "withdrawn")
        self.assertIn("wrong company9800", rows[0]["session_withdraw_reason"])


if __name__ == "__main__":
    unittest.main()
