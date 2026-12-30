"""Task 203: stored training fields visible on screen.

The English trainer name is shown exact on screen.
"""

import sqlite3

from tests.test_quarter_month import QuarterBase


class TrainingFields203Test(QuarterBase):
    def test_date_trainer_evidence_trigger_shown_exact(self):
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO training_records(record_id,worker_id,topic,"
            "standard,training_date,trainer_or_evaluator,expiry_kind,"
            "trigger_event,trigger_date,evidence) VALUES(?,?,?,?,?,"
            "?,?,?,?,?)",
            (
                "T203",
                "W01",
                "fall protection",
                "1926.503",
                "2027-03-04",
                "Trainer Sara",
                "trigger",
                "observed unsafe act",
                "2027-04-05",
                "signed sheet 203",
            ),
        )
        conn.commit()
        conn.close()
        _s, _h, body = self.c.request("GET", "/training?asof=2027-04-06")
        for text in (
            "Training date",
            "Trainer or evaluator",
            "Evidence",
            "2027-03-04",
            "Trainer Sara",
            "signed sheet 203",
            "observed unsafe act",
            "2027-04-05",
        ):
            self.assertIn(text, body)
