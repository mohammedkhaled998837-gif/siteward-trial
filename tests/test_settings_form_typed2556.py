"""Typed unknown form value on the Settings POST door.

The Settings page has two POST doors: the general settings form
(no ``form`` field) and the handover form (``form=handover``).
Any other typed ``form`` value must be refused by name, never
fall through to the general settings door in silence -- valid
settings fields would save while handover fields are ignored, so
a submission meant as a handover records something else.

Hand calc: settings saved first (company Original2556, manager
Layla2556 since 2027-01-01, horizon 45). form=banana with valid
settings naming company Changed2556 is refused naming "banana"
and "handover", company stays Original2556. form=HANDOVER with
handover fields is refused naming "HANDOVER", manager stays
Layla2556 with one tenure row. form= (empty) saves Changed2556
303; form=handover records New2556 303; no form field saves 303.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

VALID = {
    "rule_set": "US-OSHA-1904",
    "company_name": "Original2556",
    "import_date_format": "DMY",
    "hours_grain": "worker",
    "trir_numerator": "HIJ",
    "safety_manager_name": "Layla2556",
    "safety_manager_since": "2027-01-01",
    "training_alert_horizon_days": "45",
    "hot_work_fire_watch_minutes": "30",
}

HANDOVER = {
    "new_manager_name": "New2556",
    "effective_date": "2027-02-01",
    "reason": "Rotation2556",
    "reassign_open_actions": "no",
}


class SettingsFormTypedTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))
        status, _h, body = self.c.post("/settings", VALID)
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self):
        os.unlink(self.db)

    def setting(self, key):
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchall()
        conn.close()
        return rows[0][0] if rows else ""

    def tenure(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT name,effective_from,effective_to FROM manager_tenure ORDER BY id"
        ).fetchall()
        conn.close()
        return rows

    def test_unknown_typed_form_refused_by_name_nothing_saved(self):
        status, _h, body = self.c.post(
            "/settings",
            dict(VALID, company_name="Changed2556", form="banana"),
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("banana", body)
        self.assertIn("handover", body)
        self.assertEqual(self.setting("company_name"), "Original2556")

        status, _h, body = self.c.post("/settings", dict(HANDOVER, form="HANDOVER"))
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("HANDOVER", body)
        self.assertEqual(self.setting("safety_manager_name"), "Layla2556")
        self.assertEqual(len(self.tenure()), 1)

    def test_known_and_absent_forms_still_work(self):
        status, _h, _b = self.c.post(
            "/settings", dict(VALID, company_name="Changed2556", form="")
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("company_name"), "Changed2556")

        status, _h, _b = self.c.post("/settings", dict(HANDOVER, form="handover"))
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("safety_manager_name"), "New2556")

        status, _h, _b = self.c.post(
            "/settings",
            dict(
                VALID,
                company_name="Again2556",
                safety_manager_name="New2556",
                safety_manager_since="2027-02-01",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("company_name"), "Again2556")
