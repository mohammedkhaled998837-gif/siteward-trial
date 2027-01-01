"""A plan item whose active window holds no due date is refused.

Hand calculation first (today 2027-01-11): February 2027 starts
on a Monday, so Mondays are 1, 8, 15, 22 and 6-7 February are
Saturday-Sunday. A weekly Monday item active 2027-02-02 to
2027-02-07 (Tuesday to Sunday) contains no Monday: 0
occurrences ever. A monthly item anchored 2027-01-15 active
2027-02-01 to 2027-02-14 next comes due 2027-02-15, outside
the window: 0 occurrences. A daily item on the working
calendar active only 2027-02-06 to 2027-02-07 (Saturday to
Sunday) also has 0. Recording any of them would leave an
inspection that is never chased, so each is refused naming
the window and no item stands. Controls: the weekly Monday
item active 2027-02-01 to 2027-02-07 has exactly one due
date, 2027-02-01, and the monthly item active to 2027-02-15
has exactly one, 2027-02-15; both stand.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanWindowNoDueMain1310S3Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'Alpha1310S3','2027-01-01')"
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query, params).fetchall()
        finally:
            conn.close()

    def item(self, **over):
        fields = {
            "site_id": "1",
            "area": "Bay 1310S3",
            "title": "Guardrail check1310S3",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "calendar",
            "owner": "Nadia1310S3",
            "competence_recorded": "yes",
            "active_from": "2027-02-02",
            "active_to": "2027-02-07",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        fields.update(over)
        return self.c.post("/plan/items", fields)

    def test_window_without_a_due_date_refused(self):
        # Weekly Monday, window Tuesday to Sunday: no Monday.
        status, _h, body = self.item()
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2027-02-02", body)
        self.assertIn("2027-02-07", body)
        self.assertIn("never come due", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

        # Monthly anchored the 15th, window ends the 14th.
        status, _h, body = self.item(
            frequency_kind="monthly",
            weekday="",
            anchor_date="2027-01-15",
            active_from="2027-02-01",
            active_to="2027-02-14",
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("never come due", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

        # Daily on the working calendar, Saturday-Sunday only.
        status, _h, body = self.item(
            frequency_kind="daily",
            weekday="",
            calendar="working",
            active_from="2027-02-06",
            active_to="2027-02-07",
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("never come due", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

        # Control: weekly Monday window holding Monday 2027-02-01.
        status, _h, body = self.item(active_from="2027-02-01")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("1 generated", body)
        self.assertEqual(
            self.sql("SELECT due_date FROM plan_occurrences ORDER BY due_date"),
            [("2027-02-01",)],
        )

        # Control: monthly window reaching 2027-02-15 stands.
        status, _h, body = self.item(
            title="Monthly check1310S3",
            frequency_kind="monthly",
            weekday="",
            anchor_date="2027-01-15",
            active_from="2027-02-01",
            active_to="2027-02-15",
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(2,)])


if __name__ == "__main__":
    unittest.main()
