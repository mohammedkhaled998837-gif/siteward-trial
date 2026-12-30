"""Settings validation (task 238, defects from review 167)."""

from tests.test_quarter_month import QuarterBase

VALID = {
    "rule_set": "US-OSHA-1904",
    "company_name": "Quarter Co",
    "import_date_format": "DMY",
    "hours_grain": "worker",
    "trir_numerator": "HIJ",
    "safety_manager_name": "Layla Mansour",
    "safety_manager_since": "2027-01-01",
    "training_alert_horizon_days": "45",
    "hot_work_fire_watch_minutes": "30",
}


class SettingsValidation238Tests(QuarterBase):
    def setting(self, key):
        rows = self.sql("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0][0] if rows else ""

    def test_all_bad_settings_named_once_nothing_saved(self):
        self.c.post("/settings", VALID)
        bad = dict(
            VALID,
            rule_set="XX-FAKE-238",
            import_date_format="",
            hours_grain="crew238",
            trir_numerator="ALL238",
            company_name="x" * 301,
            training_alert_horizon_days="abc",
            hot_work_fire_watch_minutes="-1",
        )
        status, _h, body = self.c.post("/settings", bad)
        self.assertTrue(status.startswith("200"), status)
        for named in (
            "XX-FAKE-238",
            "Import date format",
            "crew238",
            "ALL238",
            "301",
            "abc",
            "-1",
            "Nothing was saved",
        ):
            self.assertIn(named, body)
        self.assertEqual(self.setting("rule_set"), "US-OSHA-1904")
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
        self.assertEqual(self.setting("hot_work_fire_watch_minutes"), "30")
        self.assertEqual(self.setting("company_name"), "Quarter Co")

    def test_blanking_numeric_needs_explicit_clear(self):
        self.c.post("/settings", VALID)
        status, _h, body = self.c.post(
            "/settings", dict(VALID, training_alert_horizon_days="")
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("clear", body.lower())
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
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

    def test_huge_and_fractional_numbers_refused(self):
        self.c.post("/settings", VALID)
        for key, value in (
            ("training_alert_horizon_days", "999999999"),
            ("training_alert_horizon_days", "1.5"),
            ("hot_work_fire_watch_minutes", "999999999"),
        ):
            status, _h, body = self.c.post("/settings", dict(VALID, **{key: value}))
            self.assertTrue(status.startswith("200"), (key, value, status))
            self.assertIn(value, body)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
        self.assertEqual(self.setting("hot_work_fire_watch_minutes"), "30")
