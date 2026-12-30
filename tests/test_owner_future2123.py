"""Owner monthly issue must not freeze a month that has not begun.

Hand calc, today 2027-05-03: month 2099-01 (2099-01-01..2099-01-31)
and cutoff 2099-02-01 are both after today, so one response names
both and 0 owner reports freeze. Month 2027-05 with cutoff
2027-05-03 (today itself) issues 1 version. Month 2027-04 with
cutoff 2027-05-04 (today+1) is refused naming the cutoff and the
frozen count stays 1. The future-month draft stays viewable.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS

TODAY = date(2027, 5, 3)


class OwnerFuture2123Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: TODAY))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Owner Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2027-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Quay2123", opened_date="2027-01-01")
        self.c.post("/sites", fields)
        conn = sqlite3.connect(self.db)
        self.site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, q, p=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def issue(self, **over):
        fields = {
            "month": "2027-04",
            "site": str(self.site),
            "issuer": "Layla Mansour",
            "cutoff": "2027-05-03",
            "narrative_choice": "none",
            "narrative": "",
            "names_choice": "no",
            "reason": "",
        }
        fields.update(over)
        return self.c.post("/reports/owner/issue", fields)

    def owner_count(self):
        return self.sql("SELECT COUNT(*) FROM issued_reports WHERE kind='owner'")[0][0]

    def test_future_month_and_cutoff_refused_named_nothing_frozen(self):
        status, _h, body = self.issue(month="2099-01", cutoff="2099-02-01")
        self.assertFalse(status.startswith("303"), status)
        for text in (
            "2099-01-01",
            "2099-01-31",
            "has not begun",
            "2027-05-03",
            "cutoff",
            "2099-02-01",
        ):
            self.assertIn(text, body)
        self.assertEqual(self.owner_count(), 0)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM audit_log WHERE entity='issued report'"),
            [(0,)],
        )
        # The draft for a future month is still a preview, not a freeze.
        status, _h, body = self.c.request(
            "GET", f"/reports/owner?month=2099-01&site={self.site}"
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("DRAFT", body)
        self.assertEqual(self.owner_count(), 0)

    def test_current_month_cutoff_today_issues_next_day_cutoff_refused(self):
        status, _h, body = self.issue(month="2027-05", cutoff="2027-05-03")
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.owner_count(), 1)
        status, _h, body = self.issue(month="2027-04", cutoff="2027-05-04")
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("cutoff", body.lower())
        self.assertIn("2027-05-04", body)
        self.assertIn("2027-05-03", body)
        self.assertEqual(self.owner_count(), 1)


if __name__ == "__main__":
    unittest.main()
