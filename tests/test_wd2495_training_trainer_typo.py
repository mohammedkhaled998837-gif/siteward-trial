"""wd2495: trainer name typo corrected from the training screen.

Hand calculation: TR-2495 forklift evaluation for W01, trained
2026-06-14, expiry 2029-06-14; at 2027-01-11, horizon 30 days,
current 1 and expired 0. Trainer Danna2495 -> Dana2495 with a
written reason; dates and counts stand, old name and reason named
on the screen, trainer board CSV carries the corrected name.
"""

from tests.test_training_permits import TrainingPermitsBase


class TrainingTrainerTypoTests(TrainingPermitsBase):
    def test_trainer_typo_corrected_record_stands(self):
        _s, _h, body = self.upload_training(
            "TR-2495,W01,forklift evaluation,1910.178(l),"
            "2026-06-14,Danna2495,osha_calendar,2029-06-14,,,"
            "cert2495\n"
        )
        self.assertIn("1 imported", body)
        pk = self.sql("SELECT id FROM training_records WHERE record_id='TR-2495'")[0][0]
        for fields in (
            {"trainer_or_evaluator": "", "reason": "certificate spelling"},
            {"trainer_or_evaluator": "Danna2495", "reason": "certificate"},
            {"trainer_or_evaluator": "Dana2495", "reason": ""},
        ):
            _s, _h, body = self.c.post(f"/training/{pk}/correct-trainer", fields)
            self.assertIn("nothing was saved", body)
        self.assertEqual(
            self.sql(
                "SELECT trainer_or_evaluator FROM training_records "
                "WHERE record_id='TR-2495'"
            ),
            [("Danna2495",)],
        )
        status, _h, _b = self.c.post(
            f"/training/{pk}/correct-trainer",
            {
                "trainer_or_evaluator": "Dana2495",
                "reason": "certificate spelling2495",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        self.c.post("/settings", {"training_alert_horizon_days": "30"})
        _s, _h, body = self.c.request("GET", "/training?asof=2027-01-11")
        self.assertIn("current: 1", body)
        self.assertIn("expired: 0", body)
        self.assertIn("Dana2495", body)
        self.assertIn("Danna2495", body)
        self.assertIn("certificate spelling2495", body)
        self.assertIn("2029-06-14", body)
        _s, _h, csv_body = self.c.request(
            "GET", "/trainer-board.csv?asof=2027-01-11&horizon_days=30"
        )
        self.assertIn("Dana2495", csv_body)
        self.assertNotIn("Danna2495", csv_body)
