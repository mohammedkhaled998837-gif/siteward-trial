"""Visitor-induction acknowledgement outside site life is refused.

Hand calculation first (today 2027-01-11): Alpha1050S32 opened
2026-12-01, VI-1050S32-A inducted 2027-01-05 acknowledged
2027-01-09 stands (live 1). Closing Alpha1050S32 on 2027-01-08
would strand the acknowledgement, so closure is refused naming
it and 2027-01-09 and the site stays open. Withdraw A (live 0),
close 2027-01-08 stands, restoring A is refused naming
Alpha1050S32 and 2027-01-08 (live stays 0). Beta1050S32 opened
2026-12-01 with no records closes 2027-01-08. Recording
VI-1050S32-B there inducted 2027-01-05 acknowledged 2027-01-09
is refused naming Beta1050S32 and 2027-01-08 (live 0);
acknowledged 2027-01-08, the closure day itself, stands
(live 1). Correcting its ack_date to 2027-01-09 is refused the
same and ack_date stays 2027-01-08.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorInductionAckSiteLifeWatchdog1050S32Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name in ("Alpha1050S32", "Beta1050S32"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "9 Dock Rd",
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

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql("SELECT COUNT(*) FROM visitor_inductions WHERE withdrawn=0")

    def record(
        self, induction_id: str, site_id: str, visitor: str, ack: str
    ) -> dict[str, str]:
        return {
            "induction_id": induction_id,
            "site_id": site_id,
            "visitor_name": visitor,
            "organisation": "Org1050S32",
            "host_name": "Host1050S32",
            "inductor": "Inductor1050S32",
            "induction_date": "2027-01-05",
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": ack,
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
        }

    def test_ack_outside_site_life_refused(self) -> None:
        self.post_ok(
            "/visitor-inductions",
            self.record("VI-1050S32-A", "1", "Amal1050S32", "2027-01-09"),
        )
        self.assertEqual(self.live(), [(1,)])
        self.refused(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S32"},
            "visitor induction acknowledgement",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1"), [("",)])
        self.post_ok(
            "/visitor-inductions/1",
            {
                "form": "withdraw",
                "reason": "entered twice1050S32",
                "actor": "Lead1050S32",
                "event_date": "2027-01-11",
            },
        )
        self.assertEqual(self.live(), [(0,)])
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S32"},
        )
        self.refused(
            "/visitor-inductions/1",
            {
                "form": "restore",
                "reason": "needed1050S32",
                "actor": "Lead1050S32",
                "event_date": "2027-01-11",
            },
            "Alpha1050S32",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(0,)])
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1050S32"},
        )
        self.refused(
            "/visitor-inductions",
            self.record("VI-1050S32-B", "2", "Omar1050S32", "2027-01-09"),
            "Beta1050S32",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(0,)])
        self.post_ok(
            "/visitor-inductions",
            self.record("VI-1050S32-B", "2", "Omar1050S32", "2027-01-08"),
        )
        self.assertEqual(self.live(), [(1,)])
        correct = self.record("VI-1050S32-B", "2", "Omar1050S32", "2027-01-09")
        correct.update(
            {
                "form": "correct",
                "reason": "wrong day1050S32",
                "actor": "Lead1050S32",
                "event_date": "2027-01-11",
            }
        )
        self.refused("/visitor-inductions/2", correct, "Beta1050S32", "2027-01-08")
        self.assertEqual(
            self.sql("SELECT ack_date FROM visitor_inductions WHERE id=2"),
            [("2027-01-08",)],
        )


if __name__ == "__main__":
    unittest.main()
