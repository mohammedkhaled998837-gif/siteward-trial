"""Task 455: breaker-389 defect 3, inspection-plan caps/dates.

Plan item title/area/owner of 5000 chars and basis of 50000 were
stored; an occurrence could be completed in 2099 by a 5000-char
name, and its display due date moved to 2099 with a 5000-char
reason. Hand example, today fixed at 2028-06-15: oversized text is
refused naming actual length and limit (300 short / 10000 long, as
in tasks 308/393/397), a completion or event date more than 366
days ahead is refused naming the date, and a display due date more
than 366 days from the original due date is refused naming both;
nothing is stored. Boundary values still save.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Plan389Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        # The user chose a 366-day future-date horizon in Settings.
        self.c.post("/settings", {"future_date_horizon_days": "366"})
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co455",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard455",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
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
            "area": "Whole site455",
            "title": "General inspection455",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Layla455",
            "competence_recorded": "yes",
            "active_from": "2028-06-01",
            "active_to": "2028-06-30",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        f.update(kw)
        return self.c.post("/plan/items", f)

    def occurrence(self):
        self.assertTrue(self.item()[0].startswith("303"))
        self.c.post("/plan/generate", {"month": "2028-06"})
        return self.sql(
            "SELECT id,due_date FROM plan_occurrences ORDER BY due_date,id LIMIT 1"
        )[0]

    def test_item_text_caps_named_all_at_once(self):
        _s, _h, body = self.item(
            area="A" * 5000, title="T" * 5000, owner="O" * 5000, basis="B" * 50000
        )
        for field, length, limit in (
            ("area", 5000, 300),
            ("title", 5000, 300),
            ("owner", 5000, 300),
            ("basis", 50000, 10000),
        ):
            self.assertIn(field, body)
            self.assertIn(str(length), body)
            self.assertIn(str(limit), body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM plan_items"), [(0,)])
        # Boundary values save exactly.
        status, _h, _b = self.item(
            area="A" * 300, title="T" * 300, owner="O" * 300, basis="B" * 10000
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT LENGTH(area),LENGTH(title),LENGTH(owner),"
                "LENGTH(basis) FROM plan_items"
            ),
            [(300, 300, 300, 10000)],
        )

    def test_complete_far_future_and_huge_name_refused(self):
        oid, due = self.occurrence()
        _s, _h, body = self.c.post(
            f"/plan/occurrences/{oid}/complete",
            {
                "completed_date": "2099-01-01",
                "completed_by": "N" * 5000,
                "equipment_decision": "D" * 50000,
            },
        )
        self.assertIn("2099-01-01", body)
        self.assertIn("5000", body)
        self.assertIn("50000", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql(
                "SELECT status,completed_date,completed_by "
                f"FROM plan_occurrences WHERE id={oid}"
            ),
            [("open", "", "")],
        )
        # A real completion on the due date still saves.
        status, _h, _b = self.c.post(
            f"/plan/occurrences/{oid}/complete",
            {"completed_date": due, "completed_by": "Layla455"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                f"SELECT status,completed_date FROM plan_occurrences WHERE id={oid}"
            ),
            [("completed", due)],
        )

    def test_move_far_and_huge_reason_refused(self):
        oid, due = self.occurrence()
        _s, _h, body = self.c.post(
            f"/plan/occurrences/{oid}/move",
            {"display_due": "2099-01-01", "reason": "R" * 50000},
        )
        self.assertIn("2099-01-01", body)
        self.assertIn(due, body)
        self.assertIn("50000", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(
            self.sql(
                f"SELECT display_due,move_reason FROM plan_occurrences WHERE id={oid}"
            ),
            [("", "")],
        )
        # A move a few days out with a written reason still saves,
        # and the original due date is kept.
        status, _h, _b = self.c.post(
            f"/plan/occurrences/{oid}/move",
            {"display_due": "2028-06-20", "reason": "rain455"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                f"SELECT due_date,display_due FROM plan_occurrences WHERE id={oid}"
            ),
            [(due, "2028-06-20")],
        )

    def test_reason_caps_and_event_horizon(self):
        oid, _due = self.occurrence()
        for verb in ("missed", "cancel"):
            _s, _h, body = self.c.post(
                f"/plan/occurrences/{oid}/{verb}", {"reason": "R" * 50000}
            )
            self.assertIn("50000", body, verb)
            self.assertIn("Nothing was saved", body, verb)
        self.assertEqual(
            self.sql(f"SELECT status FROM plan_occurrences WHERE id={oid}"),
            [("open",)],
        )
        item_id = self.sql("SELECT id FROM plan_items LIMIT 1")[0][0]
        _s, _h, body = self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": "2099-01-01", "trigger": "T" * 50000},
        )
        self.assertIn("2099-01-01", body)
        self.assertIn("50000", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM plan_occurrences WHERE trigger<>''"), [(0,)]
        )
        _status, _h, body = self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": "2028-06-20", "trigger": "rainstorm455"},
        )
        self.assertIn("1 generated", body)


if __name__ == "__main__":
    unittest.main()
