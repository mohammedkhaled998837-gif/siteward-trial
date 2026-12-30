"""Settings choice/numeric trailing control characters refused.

Every settings value is stripped before validation, so a VT/FF/NEL
at either end of a choice or a numeric setting was trimmed away
and the clean value saved in silence, while an internal control
character is refused. The guard reads each value as typed and
refuses naming the field and the character code, saving nothing;
tab and ordinary spaces around a value still record.

Hand calc: BASE saves horizon 45, fire watch 30, format DMY.
Poisoned horizon/fire-watch/format saves refused, settings stay
45/30/DMY; " 46\\t" records horizon 46.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_settings_control_chars2275 import BASE


class SettingsValueControlCharsTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def setting(self, key: str) -> str:
        conn = sqlite3.connect(self.db)
        rows = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchall()
        conn.close()
        return str(rows[0][0]) if rows else ""

    def test_poisoned_numeric_and_choice_refused_nothing_saved(self) -> None:
        status, _h, _b = self.c.post("/settings", BASE)
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")

        cases = (
            (
                "training_alert_horizon_days",
                "46\x0b",
                "Training alert horizon",
                "U+000B",
                "45",
            ),
            (
                "training_alert_horizon_days",
                "\x0c47",
                "Training alert horizon",
                "U+000C",
                "45",
            ),
            (
                "training_alert_horizon_days",
                "48\x85",
                "Training alert horizon",
                "U+0085",
                "45",
            ),
            (
                "hot_work_fire_watch_minutes",
                "31\x0b",
                "Hot-work fire watch",
                "U+000B",
                "30",
            ),
            ("import_date_format", "DMY\x0c", "Import date format", "U+000C", "DMY"),
            ("hours_grain", "\x85worker", "How hours are supplied", "U+0085", "worker"),
        )
        for key, value, label, code, kept in cases:
            status, _h, body = self.c.post("/settings", dict(BASE, **{key: value}))
            self.assertTrue(status.startswith("200"), (key, status))
            self.assertIn(label, body)
            self.assertIn(code, body)
            self.assertEqual(self.setting(key), kept)

    def test_tab_and_spaces_around_number_record(self) -> None:
        self.c.post("/settings", BASE)
        status, _h, _b = self.c.post(
            "/settings", dict(BASE, training_alert_horizon_days=" 46\t")
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("training_alert_horizon_days"), "46")
