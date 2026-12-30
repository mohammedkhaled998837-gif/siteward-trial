"""Task 435: breaker429 defects.

1. Withdrawing the superseding version of a monthly/quarterly report
   silently revived the superseded version in the quarter/annual
   reconciliation and issue. Now the withdrawn latest version is
   named and blocks issue until a new version is issued; the earlier
   version never comes back silently.
2. Issuing a period that has not begun (future empty month, Dec 9999)
   froze it or 500'd. Now refused naming the period and today.
3. Reissue/withdraw reasons of 100429 chars stored in full. Now a
   named 10000-character limit, boundary stored.
Minor: bad annual year / monthly start values are named.
"""

import calendar
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Withdraw429FixTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2036, 6, 1)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co435",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Mona435",
                "safety_manager_since": "2036-01-01",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def issue_month(self, year, month, reason=""):
        end = calendar.monthrange(year, month)[1]
        return self.c.post(
            "/reports/issue",
            {
                "start": f"{year}-{month:02d}-01",
                "end": f"{year}-{month:02d}-{end}",
                "reason": reason,
            },
        )

    def latest_id(self, kind, start):
        return self.sql(
            "SELECT id FROM issued_reports WHERE kind=? AND "
            "period_start=? ORDER BY version DESC LIMIT 1",
            (kind, start),
        )[0][0]

    def test_withdrawn_superseding_month_blocks_quarter(self):
        self.assertTrue(self.issue_month(2036, 1)[0].startswith("303"))
        self.assertTrue(self.issue_month(2036, 1, "correction435")[0].startswith("303"))
        jan_v2 = self.latest_id("monthly", "2036-01-01")
        status, _h, _b = self.c.post(
            f"/reports/issued/{jan_v2}/withdraw", {"reason": "wrong figures435"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.issue_month(2036, 2)
        self.issue_month(2036, 3)
        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2036&quarter=1")
        self.assertIn("withdrawn", body.lower())
        self.assertIn("version 2", body)
        self.assertNotIn("2036-01 version 1 by", body)
        status, _h, body = self.c.post(
            "/reports/quarter/issue", {"year": "2036", "quarter": "1", "reason": ""}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("withdrawn", body.lower())
        self.assertIn("2036-01", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='quarterly'"),
            [(0,)],
        )
        # Re-issuing January (v3) unblocks the quarter.
        self.assertTrue(self.issue_month(2036, 1, "reissued435")[0].startswith("303"))
        status, _h, body = self.c.post(
            "/reports/quarter/issue", {"year": "2036", "quarter": "1", "reason": ""}
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def test_withdrawn_superseding_quarter_blocks_annual(self):
        for m in range(1, 13):
            self.assertTrue(self.issue_month(2035, m)[0].startswith("303"))
        for q in (1, 2, 3, 4):
            status, _h, body = self.c.post(
                "/reports/quarter/issue",
                {"year": "2035", "quarter": str(q), "reason": ""},
            )
            self.assertTrue(status.startswith("303"), (q, status, body))
        status, _h, _b = self.c.post(
            "/reports/quarter/issue",
            {"year": "2035", "quarter": "4", "reason": "correction435"},
        )
        self.assertTrue(status.startswith("303"), status)
        q4_v2 = self.latest_id("quarterly", "2035-10-01")
        self.c.post(f"/reports/issued/{q4_v2}/withdraw", {"reason": "wrong435"})
        _s, _h, body = self.c.request("GET", "/reports/annual?year=2035")
        self.assertIn("withdrawn", body.lower())
        status, _h, body = self.c.post(
            "/reports/annual/issue", {"year": "2035", "reason": ""}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("withdrawn", body.lower())
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='annual'"), [(0,)]
        )
        self.c.post(
            "/reports/quarter/issue",
            {"year": "2035", "quarter": "4", "reason": "reissued435"},
        )
        status, _h, body = self.c.post(
            "/reports/annual/issue", {"year": "2035", "reason": ""}
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def test_future_and_9999_periods_refused_named(self):
        for start, end in (
            ("2099-01-01", "2099-01-31"),
            ("2036-12-01", "2036-12-31"),
            ("9999-12-01", "9999-12-31"),
        ):
            status, _h, body = self.c.post(
                "/reports/issue", {"start": start, "end": end, "reason": ""}
            )
            self.assertFalse(status.startswith("500"), (start, status))
            self.assertFalse(status.startswith("303"), (start, status))
            self.assertIn(start, body)
            self.assertIn("2036-06-01", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(0,)])
        # A period that has begun still issues.
        self.assertTrue(self.issue_month(2036, 5)[0].startswith("303"))

    def test_huge_reasons_refused_boundary_stored(self):
        self.issue_month(2036, 1)
        huge = "x" * 10001
        status, _h, body = self.issue_month(2036, 1, huge)
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(1,)])
        jan = self.latest_id("monthly", "2036-01-01")
        status, _h, body = self.c.post(
            f"/reports/issued/{jan}/withdraw", {"reason": huge}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("10001", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM issued_reports WHERE id=?", (jan,)), [(0,)]
        )
        boundary = "y" * 10000
        status, _h, _b = self.c.post(
            f"/reports/issued/{jan}/withdraw", {"reason": boundary}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT LENGTH(withdraw_reason) FROM issued_reports WHERE id=?", (jan,)
            ),
            [(10000,)],
        )

    def test_bad_values_named(self):
        _s, _h, body = self.c.request("GET", "/reports/annual?year=abc435")
        self.assertIn("abc435", body)
        status, _h, body = self.c.post(
            "/reports/issue", {"start": "garbage435", "end": "2036-01-31", "reason": ""}
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("garbage435", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM issued_reports"), [(0,)])


if __name__ == "__main__":
    unittest.main()
