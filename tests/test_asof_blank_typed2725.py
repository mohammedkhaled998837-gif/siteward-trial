"""Blank/control as-of date is refused by name, never today.

Hand calc: harness today is 2027-04-15. One training record expires
2027-04-10 with a 30-day horizon, so as of 2027-03-20 it is
expiring and as of today expired. A present blank asof must not
show today's expired count; absence still means today.
"""

from urllib.parse import quote

from tests.test_training_permits import TrainingPermitsBase


class AsofBlankTypedTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.upload_training(
            "T1,W01,Crane,1926.1427,2022-04-10,Evaluator,"
            "osha_calendar,2027-04-10,,,cert\n"
        )
        self.assertIn("1 imported", body)

    def test_blank_asof_refused_by_name_no_counts(self):
        for path in (
            "/training?asof=",
            "/training?asof=%20",
            "/training?asof=%09",
            "/permits?asof=",
            "/permits?asof=%20%09",
        ):
            _s, _h, body = self.c.request("GET", path)
            self.assertIn("blank", body, path)
            self.assertIn("as-of", body, path)
            self.assertNotIn("As of 2027-04-15", body, path)
            self.assertNotIn("expired: 1", body, path)

    def test_control_asof_refused_naming_code(self):
        for typed, code in (
            ("\x0b2027-03-20", "U+000B"),
            ("2027-03-20\x85", "U+0085"),
            ("\x1b2027-03-20", "U+001B"),
        ):
            for door in ("/training", "/permits"):
                path = f"{door}?asof={quote(typed)}"
                _s, _h, body = self.c.request("GET", path)
                self.assertIn(code, body, path)
                self.assertNotIn("As of 2027-03-20", body, path)
                self.assertNotIn("expiring: 1", body, path)

    def test_absent_and_named_asof_unchanged(self):
        _s, _h, body = self.c.request("GET", "/training")
        self.assertIn("As of 2027-04-15", body)
        self.assertIn("expired: 1", body)
        for typed in ("2027-03-20", " 2027-03-20\t", "٢٠٢٧-٠٣-٢٠"):
            path = f"/training?asof={quote(typed)}"
            _s, _h, body = self.c.request("GET", path)
            self.assertIn("As of 2027-03-20", body, path)
            self.assertIn("expiring: 1", body, path)
