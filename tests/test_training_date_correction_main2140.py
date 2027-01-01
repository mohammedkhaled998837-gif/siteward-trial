"""main2140-site-1: mistyped training date correctable on screen.

Hand numbers in ~/workspace/tasks/main2140-site-1.md.
"""

from tests.test_training_permits import TrainingPermitsBase


class TrainingDateCorrectionTests(TrainingPermitsBase):
    def test_training_date_corrected_trainer_unchanged(self):
        _s, _h, body = self.upload_training(
            "TR-2140S1,W01,forklift evaluation,1910.178(l),"
            "2026-06-14,Dana2140S1,osha_calendar,2029-06-14,,,"
            "cert2140\n"
        )
        self.assertIn("1 imported", body)
        pk = self.sql("SELECT id FROM training_records WHERE record_id='TR-2140S1'")[0][
            0
        ]
        status, _h, _b = self.c.post(
            f"/training/{pk}/correct-trainer",
            {
                "trainer_or_evaluator": "Dana2140S1",
                "training_date": "2026-06-04",
                "reason": "certificate date2140",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql(
                "SELECT training_date, expiry_or_review_date "
                "FROM training_records WHERE record_id='TR-2140S1'"
            ),
            [("2026-06-04", "2029-06-14")],
        )
        for fields, needle in (
            (
                {
                    "trainer_or_evaluator": "Dana2140S1",
                    "training_date": "",
                    "reason": "blank2140",
                },
                "training_date is empty",
            ),
            (
                {
                    "trainer_or_evaluator": "Dana2140S1",
                    "training_date": "2029-06-15",
                    "reason": "after expiry2140",
                },
                "after today",
            ),
            (
                {
                    "trainer_or_evaluator": "Dana2140S1",
                    "training_date": "2026-06-04",
                    "reason": "same2140",
                },
                "nothing was saved",
            ),
        ):
            _s, _h, body = self.c.post(f"/training/{pk}/correct-trainer", fields)
            self.assertIn(needle, body)
        self.assertEqual(
            self.sql(
                "SELECT training_date FROM training_records WHERE record_id='TR-2140S1'"
            ),
            [("2026-06-04",)],
        )
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.c.request("GET", "/training?asof=2027-01-11")
        self.assertIn("current: 1", body)
        self.assertIn("2026-06-14 -&gt; 2026-06-04", body)
        self.assertIn("certificate date2140", body)
