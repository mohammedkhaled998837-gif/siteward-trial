"""Exposure over its entered limit with no action stays on Today.

Hand calculation BEFORE running. Today 2027-01-11, Alpha Yard2392.
EX-2392 silica sampled 2027-01-08: measured 62 ug/m3 against the
manager-entered limit 50 ug/m3 = 124.00% of limit, over limit,
3 days since sampled, no corrective action linked. It must stay
named on Today until converted. EX2-2392 50/50 = 100.00% at limit
and EX3-2392 45/50 = 90.00% under limit are absent. EX4-2392
75/50 = 150.00% over but withdrawn is absent. Reopening keeps
EX-2392 named. Converting it to one action (owner Nadia2392, due
2027-01-20) clears only it; that action is not overdue on
2027-01-11.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class ExposureMorningWd2392Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", dict(SITE_ANSWERS, name="Alpha Yard2392"))
        self.site_id = int(
            self.sql("SELECT id FROM sites WHERE name='Alpha Yard2392'")[0][0]
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _headers, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, sample_id: str, measured: str) -> int:
        self.post_ok(
            "/exposure",
            {
                "sample_id": sample_id,
                "site_id": str(self.site_id),
                "agent": "Respirable crystalline silica2392",
                "task_area": "Cutting bay2392",
                "sampled_date": "2027-01-08",
                "sampled_by": "Lab2392",
                "worker_or_area": "Saw operator2392",
                "measured_value": measured,
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153(d)(1) PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        return int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id=?", (sample_id,))[
                0
            ][0]
        )

    def test_over_limit_without_action_named_until_converted(self) -> None:
        over = self.add("EX-2392", "62")
        self.add("EX2-2392", "50")
        self.add("EX3-2392", "45")
        withdrawn = self.add("EX4-2392", "75")
        self.post_ok(
            f"/exposure/{withdrawn}",
            {
                "form": "withdraw",
                "reason": "Pump fault2392, sample void",
                "actor": "Dina2392",
                "event_date": "2027-01-10",
            },
        )

        register = self.get_ok("/exposure")
        self.assertIn("124.00% of limit", register)
        self.assertIn("over limit: 1", register)

        today = self.get_ok("/")
        for text in (
            "Exposure over entered limit without corrective action",
            "EX-2392",
            "Respirable crystalline silica2392",
            "Alpha Yard2392",
            "Cutting bay2392",
            "2027-01-08",
            "62 ug/m3",
            "50 ug/m3",
            "124.00% of limit",
            "no corrective action linked yet",
        ):
            self.assertIn(text, today)
        for absent in ("EX2-2392", "EX3-2392", "EX4-2392"):
            self.assertNotIn(absent, today)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("EX-2392", self.get_ok("/", reopened))

        self.post_ok(
            f"/exposure/{over}",
            {
                "form": "convert",
                "title": "Wet cutting2392",
                "owner": "Nadia2392",
                "due_date": "2027-01-20",
            },
        )
        today = self.get_ok("/")
        self.assertNotIn("EX-2392", today)
        self.assertNotIn("Wet cutting2392", today)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM actions WHERE exposure_sample_id=?", (over,)
            ),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
