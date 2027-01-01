"""Weekly weekend item on a working calendar can never come due.

Hand calculation first (today 2027-01-11): January 2027 Saturdays
are 2, 9, 16, 23, 30 (five) and Fridays are 1, 8, 15, 22, 29
(five). A weekly Saturday item on the working calendar (Monday to
Friday) generates no occurrence in January or ever, so recording
it is refused naming Saturday and the working calendar, and no
item stands. The same Saturday item on the calendar calendar is
accepted and generating 2027-01 makes its five Saturdays; a
weekly Friday item on the working calendar is accepted and makes
its five Fridays.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanWeeklyWeekendWorkingMain1153S4Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) "
            "VALUES(1,'Alpha1153S4','2027-01-01')"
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
            "area": "Bay 1153S4",
            "title": "Weekly guardrail check1153S4",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "5",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Nadia1153S4",
            "competence_recorded": "yes",
            "active_from": "2027-01-01",
            "active_to": "2027-01-31",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        fields.update(over)
        return self.c.post("/plan/items", fields)

    def test_weekend_weekly_on_working_calendar_refused(self):
        status, _h, body = self.item()
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Saturday", body)
        self.assertIn("working", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

        status, _h, body = self.item(weekday="6")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("Sunday", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

        # A weekday past Sunday is refused by name, never a crash.
        status, _h, body = self.item(weekday="7")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])

        # Control: Saturday on the calendar calendar stands and
        # generates its five January Saturdays.
        status, _h, body = self.item(calendar="calendar")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post("/plan/generate", {"month": "2027-01"})
        self.assertIn("5 generated", body)
        self.assertEqual(
            self.sql("SELECT due_date FROM plan_occurrences ORDER BY due_date"),
            [
                ("2027-01-02",),
                ("2027-01-09",),
                ("2027-01-16",),
                ("2027-01-23",),
                ("2027-01-30",),
            ],
        )

        # Control: Friday on the working calendar stands and
        # generates its five January Fridays.
        status, _h, body = self.item(weekday="4", title="Friday check1153S4")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        status, _h, body = self.c.post("/plan/generate", {"month": "2027-01"})
        self.assertIn("5 generated; 5 already existed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(10,)])


if __name__ == "__main__":
    unittest.main()
