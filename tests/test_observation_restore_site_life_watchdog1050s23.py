"""Withdrawn observation restored after its site closed: refused.

Hand calculation first (today 2027-01-11): Alpha1050S23 opened
2026-12-01; done round 2027-01-06; observation "Guard pin
missing1050S23" observed 2027-01-09 -> live 1, withdrawn 0.
Withdraw it -> live 0, withdrawn 1. Close Alpha1050S23 on
2027-01-08 stands (round inside site life, observation
withdrawn). Restoring the observation must be refused naming
Alpha1050S23 closed 2027-01-08; live stays 0, withdrawn stays 1.
Control: reopen the site with a reason, restore stands: live 1,
withdrawn 0.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ObservationRestoreSiteLifeWatchdog1050s23Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1050S23",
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
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-06",
                "inspector": "Mona1050S23",
                "area": "Deck1050S23",
                "status": "done",
                "notes": "",
            },
        )
        self.post_ok(
            "/inspections/1",
            {
                "form": "observation",
                "observed_date": "2027-01-09",
                "observer": "Mona1050S23",
                "location": "Deck edge1050S23",
                "severity": "high",
                "description": "Guard pin missing1050S23",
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

    def counts(self) -> tuple[int, int]:
        live = int(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=0")[0][0]
        )
        gone = int(
            self.sql("SELECT COUNT(*) FROM observations WHERE withdrawn=1")[0][0]
        )
        return live, gone

    def test_restore_after_site_closed_before_observed_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 0))
        self.post_ok("/observations/1/withdraw", {"reason": "duplicate sheet1050S23"})
        self.assertEqual(self.counts(), (0, 1))
        self.post_ok(
            "/sites/1/close",
            {
                "closed_date": "2027-01-08",
                "closure_reason": "work finished1050S23",
            },
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=1")[0][0],
            "2027-01-08",
        )
        status, _h, body = self.c.post(
            "/observations/1/restore", {"reason": "sheet confirmed1050S23"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Alpha1050S23", body)
        self.assertIn("2027-01-08", body)
        self.assertEqual(self.counts(), (0, 1))

        self.post_ok("/sites/1/reopen", {"reason": "closure date wrong1050S23"})
        status, _h, body = self.c.post(
            "/observations/1/restore", {"reason": "sheet confirmed1050S23"}
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.counts(), (1, 0))


if __name__ == "__main__":
    unittest.main()
