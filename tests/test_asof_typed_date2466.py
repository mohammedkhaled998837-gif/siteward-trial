"""A typed as-of date that is not a date is refused by name.

Hand calc: harness today is 2027-04-15. One training record expires
2027-04-10 with a 30-day horizon, so as of 2027-03-20 it is
expiring (2027-03-20 + 30 days = 2027-04-19) and as of today it is
expired. A typed asof=2027-13-40 must not silently show today's
expired count; it is refused naming the typed value, with no counts.
"""

from tests.test_training_permits import TrainingPermitsBase


class AsofTypedDateTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.upload_training(
            "T1,W01,Crane,1926.1427,2022-04-10,Evaluator,"
            "osha_calendar,2027-04-10,,,cert\n"
        )
        self.assertIn("1 imported", body)

    def test_valid_asof_counts_as_chosen(self):
        _s, _h, body = self.c.request("GET", "/training?asof=2027-03-20")
        self.assertIn("As of 2027-03-20", body)
        self.assertIn("expiring: 1", body)

    def test_absent_asof_is_today(self):
        _s, _h, body = self.c.request("GET", "/training")
        self.assertIn("As of 2027-04-15", body)
        self.assertIn("expired: 1", body)

    def test_bad_asof_refused_by_name_no_counts(self):
        for path, typed in (
            ("/training?asof=2027-13-40", "2027-13-40"),
            ("/training?asof=next-week", "next-week"),
            ("/permits?asof=2027-02-30", "2027-02-30"),
            ("/permits?asof=15/04/2027", "15/04/2027"),
        ):
            _s, _h, body = self.c.request("GET", path)
            self.assertIn(typed, body, path)
            self.assertIn("not a valid date", body, path)
            self.assertNotIn("As of 2027-04-15", body, path)
            self.assertNotIn("expired: 1", body, path)
