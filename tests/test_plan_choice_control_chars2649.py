"""Plan item choice control characters refused naming field and code.

Hand example: a clean weekly item records (count 1). A control
character in any of the five closed choices (frequency_kind,
item_type, calendar, competence_recorded, shift_duty_cover) is
refused naming the field and its U+ code, count stays 1. An unknown
typed choice is refused naming the typed value; an empty required
choice stays the required refusal.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanChoiceControlCharsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co2649",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard2649",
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

    def count(self):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute("SELECT COUNT(*) FROM plan_items").fetchone()[0]
        finally:
            conn.close()

    def item(self, **kw):
        f = {
            "site_id": "1",
            "area": "Whole site2649",
            "title": "General inspection2649",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Layla2649",
            "competence_recorded": "yes",
            "active_from": "2027-05-01",
            "active_to": "2027-05-31",
            "plan_version": "1",
            "shift_duty_cover": "",
        }
        f.update(kw)
        return self.c.post("/plan/items", f)

    def test_choice_control_characters_refused_named(self):
        status, _h, _b = self.item()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count(), 1)
        for kw, needles in (
            ({"frequency_kind": "\x0bweekly"}, ("frequency_kind", "U+000B")),
            ({"item_type": "general\x1b"}, ("item_type", "U+001B")),
            ({"calendar": "\x0cworking"}, ("calendar", "U+000C")),
            ({"competence_recorded": "yes\x85"}, ("competence_recorded", "U+0085")),
            ({"shift_duty_cover": "in_plan\x7f"}, ("shift_duty_cover", "U+007F")),
        ):
            status, _h, body = self.item(**kw)
            self.assertTrue(status.startswith("200"), (status, kw))
            for needle in needles:
                self.assertIn(needle, body, kw)
            self.assertEqual(self.count(), 1, kw)

    def test_unknown_and_empty_choice_unchanged(self):
        status, _h, body = self.item(frequency_kind="banana2649")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("banana2649", body)
        self.assertEqual(self.count(), 0)
        status, _h, body = self.item(frequency_kind="")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("frequency_kind is required", body)
        self.assertEqual(self.count(), 0)
