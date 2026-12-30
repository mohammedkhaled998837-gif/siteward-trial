"""A training withdraw reason over the program limit is refused.

Hand calc: reasons elsewhere cap at 10000 characters. Import 2
records; withdrawing with a 10001-character reason must be refused
naming the field, its actual length and the limit, storing nothing
(record not withdrawn, no audit row). Exactly 10000 records whole
and withdraws; an ordinary reason still withdraws the other record.
"""

from tests.test_training_permits import TrainingPermitsBase


class TrainingWithdrawReasonLimitTests(TrainingPermitsBase):
    def setUp(self):
        super().setUp()
        _s, _h, body = self.upload_training(
            "WL-1,W01,Crane,1926.1427,2026-01-10,Trainer,"
            "osha_calendar,2031-01-10,,,cert1\n",
            "WL-2,W02,Crane,1926.1427,2026-01-10,Trainer,"
            "osha_calendar,2031-01-10,,,cert2\n",
        )
        assert "2 imported" in body, body
        self.pk1 = self.sql("SELECT id FROM training_records WHERE record_id='WL-1'")[
            0
        ][0]
        self.pk2 = self.sql("SELECT id FROM training_records WHERE record_id='WL-2'")[
            0
        ][0]

    def withdrawn(self, pk):
        return self.sql(
            "SELECT withdrawn, length(withdraw_reason) "
            f"FROM training_records WHERE id={pk}"
        )[0]

    def test_over_limit_refused_named_nothing_stored(self):
        audits = self.sql("SELECT COUNT(*) FROM audit_log")[0][0]
        _s, _h, body = self.c.post(
            f"/training/{self.pk1}/withdraw", {"reason": "x" * 10001}
        )
        self.assertIn("withdraw reason", body.lower())
        self.assertIn("10001", body)
        self.assertIn("10000", body)
        self.assertEqual(self.withdrawn(self.pk1), (0, 0))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM audit_log")[0][0], audits)

    def test_at_limit_and_ordinary_reason_withdraw(self):
        status, _h, _b = self.c.post(
            f"/training/{self.pk1}/withdraw", {"reason": "y" * 10000}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.withdrawn(self.pk1), (1, 10000))
        status, _h, _b = self.c.post(
            f"/training/{self.pk2}/withdraw",
            {"reason": "entered twice"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.withdrawn(self.pk2), (1, 13))
