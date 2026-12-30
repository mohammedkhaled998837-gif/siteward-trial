"""Plan item window horizon: a wrong-year start never comes due.

Hand example, today fixed at 2027-04-15 (today+366 = 2028-04-15):
active_from 2028-04-16 and 2099-01-01, and a monthly anchor of
2099-01-19, are refused naming field, date and limit, saving
nothing; an active window of 3661 days (2027-04-15..2037-04-23)
is refused naming the window and the 3660 limit. A start exactly
2028-04-15 and a window of exactly 3660 days
(2027-04-15..2037-04-22) record.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanWindowHorizonTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co2217",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard2217",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2027-01-01",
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

    def item(self, **kw):
        f = {
            "site_id": "1",
            "area": "Whole site2217",
            "title": "General inspection2217",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Layla2217",
            "competence_recorded": "yes",
            "active_from": "2027-05-01",
            "active_to": "2027-05-31",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        f.update(kw)
        return self.c.post("/plan/items", f)

    def count(self):
        return self.sql("SELECT COUNT(*) FROM plan_items")[0][0]

    def test_wrong_year_start_and_anchor_refused_named(self):
        for kw, needles in (
            (
                {"active_from": "2028-04-16", "active_to": "2028-05-16"},
                ("active_from", "2028-04-16", "366", "2028-04-15"),
            ),
            (
                {"active_from": "2099-01-01", "active_to": "2099-01-31"},
                ("active_from", "2099-01-01", "366"),
            ),
            (
                {
                    "frequency_kind": "monthly",
                    "weekday": "",
                    "anchor_date": "2099-01-19",
                },
                ("anchor_date", "2099-01-19", "366"),
            ),
        ):
            _s, _h, body = self.item(**kw)
            for needle in needles:
                self.assertIn(needle, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.count(), 0)
        # Boundary start records.
        status, _h, _b = self.item(active_from="2028-04-15", active_to="2028-05-15")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count(), 1)

    def test_window_over_3660_days_refused_named(self):
        _s, _h, body = self.item(active_from="2027-04-15", active_to="2037-04-23")
        for needle in ("active_to", "2037-04-23", "3661", "3660"):
            self.assertIn(needle, body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.count(), 0)
        # Exactly 3660 days records whole.
        status, _h, _b = self.item(active_from="2027-04-15", active_to="2037-04-22")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT active_from,active_to FROM plan_items"),
            [("2027-04-15", "2037-04-22")],
        )


if __name__ == "__main__":
    unittest.main()
