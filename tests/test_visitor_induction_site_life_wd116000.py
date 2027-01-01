"""Visitor induction dated outside its site's life is refused.

Hand calculation first (today 2027-01-11): Alpha116000 opened
2026-12-01, VI-116000 induction 2027-01-07 stands (live 1).
Close Alpha116000 2027-01-08. VI-116001 induction 2027-01-09
is refused naming Alpha116000 and 2027-01-08, live stays 1.
Correcting VI-116000 to 2027-01-09 is refused the same and its
date stays 2027-01-07. Beta116000 opened 2027-01-05: an
induction dated 2027-01-04 is refused naming Beta116000 and
2027-01-05; VI-116002 induction 2027-01-09 stands (live 2).
Closing Beta116000 at 2027-01-08 would strand it, so closure
is refused naming the visitor induction and 2027-01-09 and
Beta116000 stays open. Withdraw VI-116002, close Beta116000
2027-01-08 stands, restoring VI-116002 is refused naming
Beta116000 and 2027-01-08, live stays 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class VisitorInductionSiteLifeWd116000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        for name, opened in (
            ("Alpha116000", "2026-12-01"),
            ("Beta116000", "2027-01-05"),
        ):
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
                    "opened_date": opened,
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
        self, induction_id: str, site_id: str, visitor: str, day: str
    ) -> dict[str, str]:
        return {
            "induction_id": induction_id,
            "site_id": site_id,
            "visitor_name": visitor,
            "organisation": "Org116000",
            "host_name": "Host116000",
            "inductor": "Inductor116000",
            "induction_date": day,
            "topics": "assembly point, PPE",
            "escort": "escorted",
            "acknowledgement": "acknowledged",
            "ack_date": day,
            "ack_method": "signed sheet",
            "validity_days": "30",
            "notes": "",
        }

    def test_induction_outside_site_life_refused(self) -> None:
        self.post_ok(
            "/visitor-inductions",
            self.record("VI-116000", "1", "Amal116000", "2027-01-07"),
        )
        self.assertEqual(self.live(), [(1,)])
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished116000"},
        )
        self.refused(
            "/visitor-inductions",
            self.record("VI-116001", "1", "Omar116000", "2027-01-09"),
            "Alpha116000",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(1,)])
        correct = self.record("VI-116000", "1", "Amal116000", "2027-01-09")
        correct.update(
            {
                "form": "correct",
                "reason": "wrong day116000",
                "actor": "Lead116000",
                "event_date": "2027-01-11",
            }
        )
        self.refused("/visitor-inductions/1", correct, "Alpha116000", "2027-01-08")
        self.assertEqual(
            self.sql("SELECT induction_date FROM visitor_inductions WHERE id=1"),
            [("2027-01-07",)],
        )
        self.refused(
            "/visitor-inductions",
            self.record("VI-116003", "2", "Sara116000", "2027-01-04"),
            "Beta116000",
            "2027-01-05",
        )
        self.post_ok(
            "/visitor-inductions",
            self.record("VI-116002", "2", "Layla116000", "2027-01-09"),
        )
        self.assertEqual(self.live(), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished116000"},
            "visitor induction",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])
        self.post_ok(
            "/visitor-inductions/2",
            {
                "form": "withdraw",
                "reason": "entered twice116000",
                "actor": "Lead116000",
                "event_date": "2027-01-11",
            },
        )
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished116000"},
        )
        self.refused(
            "/visitor-inductions/2",
            {
                "form": "restore",
                "reason": "needed116000",
                "actor": "Lead116000",
                "event_date": "2027-01-11",
            },
            "Beta116000",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(1,)])


if __name__ == "__main__":
    unittest.main()
