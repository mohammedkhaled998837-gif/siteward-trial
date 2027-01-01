"""A hazard recorded at the wrong site is correctable once its
action is withdrawn, and the withdrawn action moves with it.

Hand calculation first (today 2027-01-11, sites Alpha2310S46 id 1
and Beta2310S46 id 2 opened 2026-12-01): HZ-A2310S46 reported
2027-01-06 at Alpha, really Beta, converted due 2027-01-20, action
withdrawn, so open again (age 5 days); HZ-B2310S46 reported
2027-01-08 at Alpha, converted, action live; HZ-C2310S46 reported
2027-01-10 at Beta, unconverted, open (age 1 day). Live 3, open 2,
converted 1, median open age (5 + 1) / 2 = 3; live per site
Alpha 2, Beta 1. Moving B to Beta is refused under its live
action. Moving A to Beta stands, carrying its withdrawn action:
live per site Alpha 1, Beta 2, counts and median unchanged.
Restoring A's action stands open at Beta: open 1, converted 2.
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


class HazardWrongSiteOpenAgainTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/sites", {"name": "Alpha2310S46", **SITE})
        self.post_ok("/sites", {"name": "Beta2310S46", **SITE})
        for report_id, kind, site_id, reported in (
            ("HZ-A2310S46", "hazard", "1", "2027-01-06"),
            ("HZ-B2310S46", "near_miss", "1", "2027-01-08"),
            ("HZ-C2310S46", "hazard", "2", "2027-01-10"),
        ):
            self.post_ok(
                "/hazards",
                {
                    "report_id": report_id,
                    "kind": kind,
                    "site_id": site_id,
                    "reported_date": reported,
                    "reporter": "Dana2310S46",
                    "location": "Bay 3",
                    "description": f"Guard rail missing {report_id}",
                    "immediate_action": "Area cordoned",
                },
            )
        for pk, title in (
            (1, "Fit guard rail A2310S46"),
            (2, "Fit guard rail B2310S46"),
        ):
            self.post_ok(
                f"/hazards/{pk}/convert",
                {"title": title, "owner": "Sam2310S46", "due_date": "2027-01-20"},
            )
        self.action_a = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=1")[0][0]
        )
        self.action_b = int(
            self.sql("SELECT action_id FROM hazard_reports WHERE id=2")[0][0]
        )
        self.post_ok(
            f"/actions/{self.action_a}/withdraw",
            {"reason": "duplicate job2310S46"},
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

    def live_per_site(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT site_id, COUNT(*) FROM hazard_reports "
            "WHERE withdrawn=0 GROUP BY site_id ORDER BY site_id"
        )

    def correct_site(self, pk: int, site_id: str) -> tuple[str, str]:
        row = self.sql(
            "SELECT kind, reported_date, reporter, location, "
            f"description, immediate_action FROM hazard_reports WHERE id={pk}"
        )[0]
        status, _h, body = self.c.post(
            f"/hazards/{pk}/edit",
            {
                "kind": str(row[0]),
                "site_id": site_id,
                "reported_date": str(row[1]),
                "reporter": str(row[2]),
                "location": str(row[3]),
                "description": str(row[4]),
                "immediate_action": str(row[5]),
                "reason": "recorded at the wrong site2310S46",
            },
        )
        return str(status), str(body)

    def test_wrong_site_correctable_after_action_withdrawn(self) -> None:
        self.assertEqual(self.counts(), (3, 2, 1, 0))
        self.assertEqual(self.live_per_site(), [(1, 2), (2, 1)])

        # Control: B's action is live at Alpha, so B cannot move.
        status, body = self.correct_site(2, "2")
        self.assertTrue(status.startswith("400"), (status, body[-600:]))
        self.assertIn("converted to an action at its own site", body)
        self.assertEqual(
            self.sql("SELECT site_id FROM hazard_reports WHERE id=2"), [(1,)]
        )
        self.assertEqual(self.counts(), (3, 2, 1, 0))

        # A's action is withdrawn: the report is open again and its
        # site typo is correctable, carrying the withdrawn action.
        status, body = self.correct_site(1, "2")
        self.assertTrue(status.startswith(("200", "303")), (status, body[-600:]))
        self.assertEqual(self.counts(), (3, 2, 1, 0))
        self.assertEqual(self.live_per_site(), [(1, 1), (2, 2)])
        self.assertEqual(
            self.sql(f"SELECT site_id, status FROM actions WHERE id={self.action_a}"),
            [(2, "withdrawn")],
        )
        status, _h, body = self.c.request("GET", "/hazards/1")
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertIn("Site: Beta2310S46", body)
        self.assertIn("site_id 1 -&gt; 2", body)
        status, _h, body = self.c.request("GET", "/hazards")
        self.assertIn("3 live report(s)", body)
        self.assertIn("2 open, 1 converted", body)
        self.assertIn("Median age of the 2 live open report(s): 3 day(s)", body)

        # Restoring the carried action stands at Beta, with the
        # report it answers, never live at the wrong site.
        self.post_ok(f"/actions/{self.action_a}/restore", {})
        self.assertEqual(self.counts(), (3, 1, 2, 0))
        self.assertEqual(
            self.sql(f"SELECT site_id, status FROM actions WHERE id={self.action_a}"),
            [(2, "open")],
        )


if __name__ == "__main__":
    unittest.main()
