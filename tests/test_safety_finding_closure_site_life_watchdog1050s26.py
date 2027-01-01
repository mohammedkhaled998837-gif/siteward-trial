"""Safety-walk finding closed after its site closed: refused.

Hand calculation first (today 2027-01-11): Alpha1050S26 opened
2026-12-01; walk SW-1050S26 2027-01-07; findings A due
2027-01-09, B due 2027-01-10 -> live 2, open 2, closed 0.
Close A 2027-01-09 stands -> open 1, closed 1. Closing the site
2027-01-08 must be refused naming the stranded safety finding
closure 2027-01-09. Withdraw A -> live 1, open 1, closed 0;
closing the site 2027-01-08 then stands. Restoring A and closing
B dated 2027-01-09 are refused naming Alpha1050S26 closed
2027-01-08; counts do not move. Closing B on 2027-01-08 (the
closure day itself) stands -> live 1, open 0, closed 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class SafetyFindingClosureSiteLifeWatchdog1050s26Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S26",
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
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": "SW-1050S26",
                "site_id": "1",
                "walk_date": "2027-01-07",
                "walked_by": "Mona1050S26",
                "area": "Deck1050S26",
                "notes": "",
            },
        )
        self.walk_pk = int(self.sql("SELECT id FROM safety_walks")[0][0])
        for finding_id, location, due in (
            ("F-1050S26-A", "Stairwell1050S26", "2027-01-09"),
            ("F-1050S26-B", "Walkway1050S26", "2027-01-10"),
        ):
            self.post_ok(
                f"/safety-walk/{self.walk_pk}",
                {
                    "form": "add_finding",
                    "finding_id": finding_id,
                    "location": location,
                    "description": f"Gap {finding_id}",
                    "priority": "fix this week1050S26",
                    "owner": "Foreman1050S26",
                    "action_agreed": "Refit1050S26",
                    "due_date": due,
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

    def post_refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertFalse(status.startswith("303"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body, (path, status, body[-600:]))

    def counts(self) -> tuple[int, int, int]:
        live = int(
            self.sql("SELECT COUNT(*) FROM safety_findings WHERE withdrawn=0")[0][0]
        )
        closed = int(
            self.sql(
                "SELECT COUNT(*) FROM safety_findings "
                "WHERE withdrawn=0 AND closed_date<>''"
            )[0][0]
        )
        return live, live - closed, closed

    def finding_pk(self, finding_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM safety_findings WHERE finding_id='{finding_id}'")[
                0
            ][0]
        )

    def close_finding(self, finding_id: str, closed_date: str) -> dict[str, str]:
        return {
            "form": "close",
            "closed_by": "Mona1050S26",
            "closed_date": closed_date,
            "evidence": "Rail refitted1050S26",
        }

    def test_finding_closure_after_site_closed_refused(self) -> None:
        self.assertEqual(self.counts(), (2, 2, 0))
        a_pk = self.finding_pk("F-1050S26-A")
        b_pk = self.finding_pk("F-1050S26-B")
        self.post_ok(
            f"/safety-walk/{self.walk_pk}/finding/{a_pk}",
            self.close_finding("F-1050S26-A", "2027-01-09"),
        )
        self.assertEqual(self.counts(), (2, 1, 1))

        # Closing the site before the standing closure strands it.
        self.post_refused(
            "/sites/1/close",
            {
                "closed_date": "2027-01-08",
                "closure_reason": "work finished1050S26",
            },
            "safety finding closure",
            "2027-01-09",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=1")[0][0], "")

        self.post_ok(
            f"/safety-walk/{self.walk_pk}/finding/{a_pk}",
            {
                "form": "withdraw",
                "reason": "duplicate sheet1050S26",
                "actor": "Mona1050S26",
                "event_date": "2027-01-10",
            },
        )
        self.assertEqual(self.counts(), (1, 1, 0))
        self.post_ok(
            "/sites/1/close",
            {
                "closed_date": "2027-01-08",
                "closure_reason": "work finished1050S26",
            },
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1")[0][0],
            "2027-01-08",
        )

        # Restoring revives a closure dated after the site closed.
        self.post_refused(
            f"/safety-walk/{self.walk_pk}/finding/{a_pk}",
            {
                "form": "restore",
                "reason": "sheet confirmed1050S26",
                "actor": "Mona1050S26",
                "event_date": "2027-01-11",
            },
            "Alpha1050S26",
            "2027-01-08",
        )
        self.assertEqual(self.counts(), (1, 1, 0))
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM safety_findings WHERE finding_id='F-1050S26-A'"
            )[0][0],
            1,
        )

        # Closing an open finding dated after closure is refused.
        self.post_refused(
            f"/safety-walk/{self.walk_pk}/finding/{b_pk}",
            self.close_finding("F-1050S26-B", "2027-01-09"),
            "Alpha1050S26",
            "2027-01-08",
        )
        self.assertEqual(self.counts(), (1, 1, 0))
        self.assertEqual(
            self.sql(
                "SELECT closed_date FROM safety_findings WHERE finding_id='F-1050S26-B'"
            )[0][0],
            "",
        )

        # The closure day itself stands.
        self.post_ok(
            f"/safety-walk/{self.walk_pk}/finding/{b_pk}",
            self.close_finding("F-1050S26-B", "2027-01-08"),
        )
        self.assertEqual(self.counts(), (1, 0, 1))


if __name__ == "__main__":
    unittest.main()
