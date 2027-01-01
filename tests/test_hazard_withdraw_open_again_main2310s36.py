"""A hazard open again after its action was withdrawn can itself
be withdrawn, and its action cannot be restored under it.

Hand calculation first (today 2027-01-11, site Alpha2310S36
opened 2026-12-01): HZ-A2310S36 reported 2027-01-06, converted
due 2027-01-20, action withdrawn, so open again (age 5 days);
HZ-B2310S36 reported 2027-01-08, converted with its action live;
HZ-C2310S36 reported 2027-01-10, unconverted, open (age 1 day).
Live 3, open 2, converted 1, median open age (5 + 1) / 2 = 3.
Withdrawing A as a duplicate entry stands: live 2, open 1,
converted 1, withdrawn 1, median open age 1. Restoring A's
action while A is withdrawn is refused naming the report.
Restoring A, then its action, stands: live 3, open 1,
converted 2. Withdrawing B under its live action stays refused.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

SITE = {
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
}


class HazardWithdrawOpenAgainTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha2310S36", **SITE})
        for report_id, kind, reported in (
            ("HZ-A2310S36", "hazard", "2027-01-06"),
            ("HZ-B2310S36", "near_miss", "2027-01-08"),
            ("HZ-C2310S36", "hazard", "2027-01-10"),
        ):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": "1",
                    "reported_date": reported,
                    "reporter": "Dana2310S36",
                    "location": "Bay 3",
                    "description": f"Guard rail missing {report_id}",
                    "immediate_action": "Area cordoned",
                },
            )
        for pk, title in (
            (1, "Fit guard rail A2310S36"),
            (2, "Fit guard rail B2310S36"),
        ):
            self.post_ok(
                f"/hazards/{pk}/convert",
                {"title": title, "owner": "Sam2310S36", "due_date": "2027-01-20"},
            )
        self.action_a = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1")[0][0]
        )
        self.action_b = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=2")[0][0]
        )
        self.post_ok(
            f"/actions/{self.action_a}/withdraw",
            {"reason": "duplicate job2310S36"},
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def counts(self) -> tuple[Any, ...]:
        return self.sql(
            "SELECT SUM(h.withdrawn=0), "
            "SUM(h.withdrawn=0 AND (h.action_id IS NULL "
            "OR a.status='withdrawn')), "
            "SUM(h.withdrawn=0 AND a.id IS NOT NULL "
            "AND a.status!='withdrawn'), SUM(h.withdrawn=1) "
            "FROM hazard_reports h "
            "LEFT JOIN actions a ON a.id=h.action_id"
        )[0]

    def test_open_again_report_withdraws_and_action_waits(self) -> None:
        self.assertEqual(self.counts(), (3, 2, 1, 0))
        status, _h, body = self.c.request("GET", "/hazards/1")
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertIn("action='/hazards/1/withdraw'", body)

        # Control: B's action is live, so B cannot be withdrawn.
        status, _h, body = self.c.post(
            "/hazards/2/withdraw", {"reason": "duplicate entry2310S36"}
        )
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertIn(f"action #{self.action_b}", body)
        self.assertEqual(self.counts(), (3, 2, 1, 0))

        self.post_ok("/hazards/1/withdraw", {"reason": "duplicate entry2310S36"})
        self.assertEqual(self.counts(), (2, 1, 1, 1))
        self.assertEqual(
            self.sql(
                "SELECT withdrawn, withdraw_reason FROM hazard_reports WHERE id=1"
            ),
            [(1, "duplicate entry2310S36")],
        )
        status, _h, body = self.c.request("GET", "/hazards")
        self.assertIn("2 live report(s)", body)
        self.assertIn("1 open, 1 converted", body)
        self.assertIn("Median age of the 1 live open report(s): 1 day(s)", body)

        # The withdrawn action cannot come back under a withdrawn
        # report; the report is restored first.
        status, _h, body = self.c.post(f"/actions/{self.action_a}/restore", {})
        self.assertIn("HZ-A2310S36", body)
        self.assertIn("restore the report first", body)
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={self.action_a}"),
            [("withdrawn",)],
        )
        self.assertEqual(self.counts(), (2, 1, 1, 1))

        self.post_ok("/hazards/1/restore", {})
        self.assertEqual(self.counts(), (3, 2, 1, 0))
        self.post_ok(f"/actions/{self.action_a}/restore", {})
        self.assertEqual(self.counts(), (3, 1, 2, 0))
        self.assertEqual(
            self.sql(f"SELECT status FROM actions WHERE id={self.action_a}"),
            [("open",)],
        )


if __name__ == "__main__":
    unittest.main()
