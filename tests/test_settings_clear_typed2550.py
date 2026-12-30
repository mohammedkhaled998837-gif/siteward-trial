"""Settings clear tick-boxes read as typed: only 1 clears."""

from tests.test_quarter_month import QuarterBase
from tests.test_settings_validation238 import VALID


class SettingsClearTypedTests(QuarterBase):
    def setting(self, key):
        rows = self.sql("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0][0] if rows else ""

    def test_typed_clear_other_than_1_refused_named_nothing_saved(self):
        self.c.post("/settings", VALID)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
        self.assertEqual(self.setting("hot_work_fire_watch_minutes"), "30")
        # Blank horizon + clear typed 0, company renamed in same post:
        # refused naming box and value, nothing at all saved.
        status, _h, body = self.c.post(
            "/settings",
            dict(
                VALID,
                company_name="Renamed2550 Co",
                training_alert_horizon_days="",
                clear_training_alert_horizon_days="0",
            ),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Clear the horizon", body)
        self.assertIn("&#x27;0&#x27;", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
        self.assertEqual(self.setting("company_name"), "Quarter Co")
        # Number present + clear typed yes: not silently ignored.
        status, _h, body = self.c.post(
            "/settings",
            dict(VALID, clear_hot_work_fire_watch_minutes="yes"),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Clear the fire watch", body)
        self.assertIn("yes", body)
        self.assertEqual(self.setting("hot_work_fire_watch_minutes"), "30")
        # Both bad at once: both named.
        status, _h, body = self.c.post(
            "/settings",
            dict(
                VALID,
                clear_training_alert_horizon_days="no",
                clear_hot_work_fire_watch_minutes="banana",
            ),
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Clear the horizon", body)
        self.assertIn("Clear the fire watch", body)
        self.assertIn("no", body)
        self.assertIn("banana", body)

    def test_clean_clear_and_absent_still_work(self):
        self.c.post("/settings", VALID)
        status, _h, _b = self.c.post(
            "/settings",
            dict(
                VALID,
                training_alert_horizon_days="",
                clear_training_alert_horizon_days="1",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("training_alert_horizon_days"), "")
        status, _h, _b = self.c.post(
            "/settings", dict(VALID, training_alert_horizon_days="45")
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
