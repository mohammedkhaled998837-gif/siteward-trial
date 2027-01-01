"""watchdog0908j6: trainer correction into an identical record.

Hand calculation before running: TR0908J6A for W01, topic
Crane0908J6, standard 1926.1427, trained 2027-01-04 by Dana0908J6,
osha_calendar expiry 2032-01-04, evidence cert0908j6: current 1 as
of 2027-01-11. TR0908J6B identical except trainer Omar0908J6 is a
different same-day session: current 2, records 2. Correcting
TR0908J6B's trainer to Dana0908J6 (or the respelling dana0908j6)
would make the two standing records identical in every content
field, the state import refuses, so it is refused naming
TR0908J6A; trainer stays Omar0908J6, no correction note, current
stays 2. Correcting to Petra0908J6 stands; current still 2.
"""

from tests.test_training_permits import TrainingPermitsBase


def row(rid, trainer):
    return (
        f"{rid},W01,Crane0908J6,1926.1427,2027-01-04,{trainer},"
        "osha_calendar,2032-01-04,,,cert0908j6\n"
    )


class TrainingTrainerIdenticalWatchdog0908j6Tests(TrainingPermitsBase):
    def current(self):
        _s, _h, body = self.c.request("GET", "/training?asof=2027-01-11")
        return body

    def test_trainer_correction_into_identical_record_refused(self):
        _s, _h, body = self.upload_training(row("TR0908J6A", "Dana0908J6"))
        self.assertIn("1 imported", body)
        self.assertIn("current: 1", self.current())
        _s, _h, body = self.upload_training(row("TR0908J6B", "Omar0908J6"))
        self.assertIn("1 imported", body)
        self.assertIn("current: 2", self.current())
        pk = self.sql("SELECT id FROM training_records WHERE record_id='TR0908J6B'")[0][
            0
        ]
        for trainer in ("Dana0908J6", "dana0908j6"):
            status, _h, body = self.c.post(
                f"/training/{pk}/correct-trainer",
                {
                    "trainer_or_evaluator": trainer,
                    "reason": "certificate spelling0908j6",
                },
            )
            self.assertFalse(status.startswith("303"), (status, body[-400:]))
            self.assertIn("TR0908J6A", body)
            self.assertIn("identical", body)
        self.assertEqual(
            self.sql(
                "SELECT trainer_or_evaluator, correction_note "
                "FROM training_records WHERE record_id='TR0908J6B'"
            ),
            [("Omar0908J6", "")],
        )
        self.assertIn("current: 2", self.current())
        status, _h, body = self.c.post(
            f"/training/{pk}/correct-trainer",
            {
                "trainer_or_evaluator": "Petra0908J6",
                "reason": "certificate spelling0908j6",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT trainer_or_evaluator FROM training_records "
                "WHERE record_id='TR0908J6B'"
            ),
            [("Petra0908J6",)],
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM training_records"), [(2,)])
        self.assertIn("current: 2", self.current())
