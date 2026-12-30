"""Plan item control characters refused by name, nothing saved.

Hand example: area with NUL, title with BEL, owner with ESC and
basis with DEL are each refused naming the field and the U+ code,
plan_items stays 0. Clean English area/title/owner with a tab in
the area and a two-line basis records, plan_items 1, both basis
lines stored whole.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PlanControlCharsTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co2288",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Yard2288",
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
            "area": "Whole site2288",
            "title": "General inspection2288",
            "item_type": "general",
            "basis": "owner",
            "frequency_kind": "weekly",
            "weekday": "0",
            "interval_days": "",
            "anchor_date": "",
            "shifts_per_day": "1",
            "calendar": "working",
            "owner": "Layla2288",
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

    def test_control_characters_refused_named_nothing_saved(self):
        for kw, needles in (
            ({"area": "Yard\x002288"}, ("area", "U+0000")),
            ({"title": "Inspect\x072288"}, ("title", "U+0007")),
            ({"owner": "Layla\x1b2288"}, ("owner", "U+001B")),
            ({"basis": "owner\x7f2288"}, ("basis", "U+007F")),
        ):
            _s, _h, body = self.item(**kw)
            for needle in needles:
                self.assertIn(needle, body)
            self.assertIn("Nothing was saved", body)
            self.assertEqual(self.count(), 0)

    def test_clean_name_tab_and_two_line_basis_records(self):
        status, _h, _b = self.item(
            area="Yard\t2288",
            title="General inspection2288",
            owner="Layla2288",
            basis="First line2288\nsecond line2288",
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count(), 1)
        self.assertEqual(
            self.sql("SELECT basis FROM plan_items"),
            [("First line2288\nsecond line2288",)],
        )


if __name__ == "__main__":
    unittest.main()
