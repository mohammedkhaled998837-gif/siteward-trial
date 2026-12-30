"""Plan occurrence control characters refused by name, nothing saved.

Hand example: completed_by with NUL and equipment_decision with BEL
are refused naming the field and U+ code, occurrence stays open;
clean English completed_by with a tab and a two-line decision
completes whole. Cancel reason with ESC and restore reason with VT
are refused, status unchanged; clean two-line reasons record. Event
trigger with DEL is refused and creates no row; clean English
trigger generates one.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanOccurrenceControlCharsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co2317",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard2317",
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
        status, _h, _b = self.c.post(
            "/plan/items",
            {
                "site_id": "1",
                "area": "Whole site2317",
                "title": "General inspection2317",
                "item_type": "general",
                "basis": "owner",
                "frequency_kind": "weekly",
                "weekday": "0",
                "interval_days": "",
                "anchor_date": "",
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": "Layla2317",
                "competence_recorded": "yes",
                "active_from": "2027-04-01",
                "active_to": "2027-04-30",
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.c.post("/plan/generate", {"month": "2027-04"})
        self.oids = [
            r[0]
            for r in self.sql("SELECT id FROM plan_occurrences ORDER BY due_date,id")
        ]
        self.assertGreaterEqual(len(self.oids), 2)

    def sql(self, q):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(q).fetchall()
        finally:
            conn.close()

    def status_of(self, oid):
        return self.sql(f"SELECT status FROM plan_occurrences WHERE id={oid}")[0][0]

    def test_complete_control_characters_refused_then_clean_records(self):
        oid = self.oids[0]
        due = self.sql(f"SELECT due_date FROM plan_occurrences WHERE id={oid}")[0][0]
        for form, needles in (
            (
                {"completed_date": due, "completed_by": "Lay\x00a2317"},
                ("completed_by", "U+0000"),
            ),
            (
                {
                    "completed_date": due,
                    "completed_by": "Layla2317",
                    "equipment_decision": "not\x07used2317",
                },
                ("equipment_decision", "U+0007"),
            ),
        ):
            _s, _h, body = self.c.post(f"/plan/occurrences/{oid}/complete", form)
            for needle in needles:
                self.assertIn(needle, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.status_of(oid), "open")
        status, _h, _b = self.c.post(
            f"/plan/occurrences/{oid}/complete",
            {
                "completed_date": due,
                "completed_by": "Layla\t2317",
                "equipment_decision": "First line2317\nsecond line2317",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.status_of(oid), "completed")
        self.assertEqual(
            self.sql(
                "SELECT completed_by,equipment_decision "
                f"FROM plan_occurrences WHERE id={oid}"
            ),
            [("Layla\t2317", "First line2317\nsecond line2317")],
        )

    def test_reason_and_trigger_control_characters_refused(self):
        oid = self.oids[1]
        _s, _h, body = self.c.post(
            f"/plan/occurrences/{oid}/cancel", {"reason": "closed\x1b2317"}
        )
        self.assertIn("reason", body)
        self.assertIn("U+001B", body)
        self.assertEqual(self.status_of(oid), "open")
        status, _h, _b = self.c.post(
            f"/plan/occurrences/{oid}/cancel",
            {"reason": "First reason2317\nsecond reason2317"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.status_of(oid), "cancelled")
        _s, _h, body = self.c.post(
            f"/plan/occurrences/{oid}/restore", {"reason": "back\x0b2317"}
        )
        self.assertIn("U+000B", body)
        self.assertEqual(self.status_of(oid), "cancelled")
        item_id = self.sql("SELECT id FROM plan_items ORDER BY id LIMIT 1")[0][0]
        before = self.sql("SELECT COUNT(*) FROM plan_occurrences")[0][0]
        _s, _h, body = self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": "2027-04-20", "trigger": "storm\x7f2317"},
        )
        self.assertIn("trigger", body)
        self.assertIn("U+007F", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM plan_occurrences")[0][0], before
        )
        _s, _h, body = self.c.post(
            f"/plan/items/{item_id}/event",
            {"due_date": "2027-04-20", "trigger": "Storm2317"},
        )
        self.assertIn("1 generated", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM plan_occurrences")[0][0],
            before + 1,
        )


if __name__ == "__main__":
    unittest.main()
