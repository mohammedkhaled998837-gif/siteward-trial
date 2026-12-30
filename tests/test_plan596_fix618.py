"""Breaker-596 defects: plan completion dates and duplicate query.

Hand example, today fixed at 2046-06-01: a weekly occurrence due
2046-06-08 for an item active from 2046-06-01 cannot be completed
on 2046-01-01 (before the plan period and before the item was
active) or on 2046-12-31 (in the future); both refusals name the
dates and save nothing, so the June plan cannot count either as
on time. Completing early inside the period (2046-06-05) and on
today itself still save. A report URL naming two different sites
(site=1&site=2) is refused naming the duplicated parameter instead
of silently showing the first site's figures; repeating the same
value is unambiguous and still shows that site.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Plan596Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2046, 6, 1)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co618",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Pier618", "Yard618"):
            self.c.post(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Yard Rd",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": "2046-01-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )

    def sql(self, q):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(q).fetchall()
        finally:
            conn.close()

    def occurrence(self):
        status, _h, _b = self.c.post(
            "/plan/items",
            {
                "site_id": "1",
                "area": "Whole site618",
                "title": "General inspection618",
                "item_type": "general",
                "basis": "owner",
                "frequency_kind": "weekly",
                "weekday": "0",
                "interval_days": "",
                "anchor_date": "",
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": "Layla618",
                "competence_recorded": "yes",
                "active_from": "2046-06-01",
                "active_to": "2046-06-30",
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.c.post("/plan/generate", {"month": "2046-06"})
        return self.sql(
            "SELECT id,due_date FROM plan_occurrences ORDER BY due_date,id LIMIT 1"
        )[0]

    def complete(self, oid, completed_date):
        return self.c.post(
            f"/plan/occurrences/{oid}/complete",
            {"completed_date": completed_date, "completed_by": "Layla618"},
        )

    def state(self, oid):
        return self.sql(
            f"SELECT status,completed_date FROM plan_occurrences WHERE id={oid}"
        )

    def test_completion_before_period_or_future_refused_named(self):
        oid, due = self.occurrence()
        # Before the item was active and before the June period.
        _s, _h, body = self.complete(oid, "2046-01-01")
        for needle in ("2046-01-01", "2046-06-01", due, "Nothing was saved"):
            self.assertIn(needle, body)
        self.assertEqual(self.state(oid), [("open", "")])
        # In the future relative to today (2046-06-01), even though
        # it is inside the old 366-day horizon.
        _s, _h, body = self.complete(oid, "2046-12-31")
        for needle in ("2046-12-31", "2046-06-01", "Nothing was saved"):
            self.assertIn(needle, body)
        self.assertEqual(self.state(oid), [("open", "")])
        # The June plan must not count either attempt as on time.
        _s, _h, body = self.c.request("GET", "/plan?month=2046-06&as_of=2046-06-01")
        self.assertNotIn("on time 1/", body)
        # Completing on today itself still saves.
        status, _h, _b = self.complete(oid, "2046-06-01")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.state(oid), [("completed", "2046-06-01")])

    def test_duplicate_conflicting_site_query_refused_named(self):
        for query in ("site=1&site=2", "site=2&site=1", "site=all&site=1"):
            status, _h, body = self.c.request("GET", f"/reports?{query}")
            self.assertTrue(status.startswith("400"), (query, status))
            self.assertIn("site", body, query)
            self.assertIn("more than once", body, query)
        # The same value twice is unambiguous and still works.
        status, _h, body = self.c.request("GET", "/reports?site=1&site=1")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Pier618", body)


if __name__ == "__main__":
    unittest.main()
