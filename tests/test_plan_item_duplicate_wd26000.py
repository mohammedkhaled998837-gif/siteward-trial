"""Identical plan item resubmitted: denominator must not double.

Hand calculation first (today 2027-01-11): one weekly Monday item
active 2027-02-01 to 2027-02-28. February 2027 Mondays are
1, 8, 15, 22, so generating 2027-02 makes exactly 4 occurrences and
the planned denominator is 4. Resubmitting the identical item (same
every field, numbers written 00/01/01, title and owner respelled by
case and spacing) is refused naming the standing item; items stay 1
and February still generates 4 in total. The same item under a
different owner is a different standing item: accepted, and February
then holds his 4 beside hers, 8 in total.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanItemDuplicateWd26000Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.c.request("GET", "/settings")  # create schema
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO sites(id,name,opened_date) VALUES(1,'Alpha26000','2027-01-01')"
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
            "area": "Bay 26000",
            "title": "Weekly guardrail check26000",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Nadia26000",
            "competence_recorded": "yes",
            "active_from": "2027-02-01",
            "active_to": "2027-02-28",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        fields.update(over)
        return self.c.post("/plan/items", fields)

    def test_identical_plan_item_refused_denominator_stands(self):
        status, _h, body = self.item()
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        standing = self.sql("SELECT id FROM plan_items")[0][0]

        status, _h, body = self.item(
            area=" bay  26000 ",
            title="WEEKLY GUARDRAIL CHECK26000",
            weekday="00",
            shifts_per_day="01",
            owner=" nadia26000 ",
            plan_version="01",
        )
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("already recorded", body)
        self.assertIn(f"#{standing}", body)
        self.assertIn("Weekly guardrail check26000", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(1,)])

        status, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("4 generated", body)
        self.assertEqual(
            self.sql("SELECT due_date FROM plan_occurrences ORDER BY due_date"),
            [
                ("2027-02-01",),
                ("2027-02-08",),
                ("2027-02-15",),
                ("2027-02-22",),
            ],
        )
        status, _h, body = self.c.request("GET", "/plan?month=2027-02&as_of=2027-02-28")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Planned 4 =", body)
        self.assertIn("denominator 4", body)

        # A different owner is a different standing item.
        status, _h, body = self.item(owner="Omar26000")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(2,)])
        status, _h, body = self.c.post("/plan/generate", {"month": "2027-02"})
        self.assertIn("4 generated; 4 already existed", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_occurrences"), [(8,)])


if __name__ == "__main__":
    unittest.main()
