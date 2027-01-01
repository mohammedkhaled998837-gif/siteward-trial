"""Superscript digits pass str.isdigit() but int() raises on them.

Every whole-number field read from the screen or the URL must refuse
such a value by name instead of returning a 500, and Arabic-Indic
digits must be read and stored in their canonical ASCII spelling,
never verbatim.
"""

from urllib.parse import quote

from tests.test_quarter_month import QuarterBase

SETTINGS = {
    "rule_set": "US-OSHA-1904",
    "company_name": "Whole Co",
    "import_date_format": "DMY",
    "hours_grain": "worker",
    "trir_numerator": "HIJ",
    "safety_manager_name": "Mgr Whole",
    "safety_manager_since": "2027-01-01",
    "training_alert_horizon_days": "45",
    "hot_work_fire_watch_minutes": "30",
}


class SuperscriptWholeNumbers(QuarterBase):
    def setUp(self):
        super().setUp()
        self.c.post("/settings", SETTINGS)
        self.make_site("Whole Site")

    def setting(self, key):
        rows = self.sql("SELECT value FROM settings WHERE key=?", (key,))
        return rows[0][0] if rows else ""

    def test_reports_superscript_site_refused_named_not_500(self):
        status, _h, body = self.c.request("GET", "/reports?site=" + quote("²"))
        self.assertFalse(status.startswith("500"), status)
        self.assertIn("²", body)
        self.assertIn("does not exist", body)

    def test_year_superscript_site_refused_named_not_500(self):
        status, _h, body = self.c.request("GET", "/year?site=" + quote("²"))
        self.assertFalse(status.startswith("500"), status)
        self.assertTrue(status.startswith("404"), status)
        self.assertIn("²", body)
        self.assertIn("does not exist", body)
        self.assertIn("Nothing was produced or saved", body)

    def test_arabic_site_number_selects_that_site(self):
        for path in ("/reports?site=", "/year?site="):
            status, _h, body = self.c.request("GET", path + quote("١"))
            self.assertTrue(status.startswith("200"), (path, status))
            self.assertIn("Whole Site", body)

    def test_settings_superscript_refused_named_nothing_saved(self):
        for key, label in (
            ("training_alert_horizon_days", "Training alert horizon (days)"),
            ("hot_work_fire_watch_minutes", "Hot-work fire watch (minutes)"),
        ):
            status, _h, body = self.c.post("/settings", dict(SETTINGS, **{key: "²"}))
            self.assertFalse(status.startswith("500"), (key, status))
            self.assertTrue(status.startswith("200"), (key, status))
            self.assertIn(label, body)
            self.assertIn("²", body)
            self.assertIn("whole number", body)
            self.assertIn("Nothing was saved", body)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
        self.assertEqual(self.setting("hot_work_fire_watch_minutes"), "30")

    def test_settings_arabic_digits_stored_canonical(self):
        status, _h, _b = self.c.post(
            "/settings",
            dict(
                SETTINGS,
                training_alert_horizon_days="٤٥",
                hot_work_fire_watch_minutes="٣٠",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.setting("training_alert_horizon_days"), "45")
        self.assertEqual(self.setting("hot_work_fire_watch_minutes"), "30")

    def incident(self, **extra):
        fields = {
            "employee_name": "Worker Whole",
            "site_id": "1",
            "incident_date": "2027-03-10",
            "learned_date": "2027-03-11",
            "description": "fall whole",
            "new_case": "1",
            "work_related": "1",
            "days_away": "3",
            "restriction_days": "0",
            "case_type": "injury",
            "medical_beyond_first_aid": "1",
        }
        fields.update(extra)
        return self.c.post("/incidents/new", fields)

    def test_incident_superscript_time_refused_named_nothing_saved(self):
        for field, label in (
            ("incident_time", "Time of incident"),
            ("time_began_work", "Time work began"),
        ):
            status, _h, body = self.incident(**{field: "²:30"})
            self.assertFalse(status.startswith("500"), (field, status))
            self.assertTrue(status.startswith("200"), (field, status))
            self.assertIn(label, body)
            self.assertIn("²:30", body)
            self.assertIn("nothing was saved", body)
        self.assertEqual(self.sql("SELECT count(*) FROM incidents"), [(0,)])

    def test_incident_arabic_time_stored_canonical(self):
        status, _h, _b = self.incident(incident_time="٩:٣٠", time_began_work="٧:٠٠")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT incident_time, time_began_work FROM incidents"),
            [("09:30", "07:00")],
        )
