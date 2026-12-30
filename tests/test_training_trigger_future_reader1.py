"""Hand expectation: today is 2027-01-11. A retraining trigger is
an event that happened, so a trigger dated tomorrow (2027-01-12,
the one-day typo) is refused by line naming the date and today,
and nothing imports. A trigger dated today imports as before."""

import unittest
from datetime import date

from siteward.importing import parse_training

HEADER = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence\n"
)


def parse(trigger_date: str):
    text = HEADER + (
        f"T1,EMP-1,Forklift,1910.178,2027-01-05,Sara,trigger,,"
        f"near miss,{trigger_date},sheet\n"
    )
    return parse_training(
        text,
        worker_ids=["EMP-1"],
        existing_ids=[],
        slash_format="DMY",
        today=date(2027, 1, 11),
    )


class TrainingTriggerFutureTest(unittest.TestCase):
    def test_tomorrow_trigger_refused_today_imports(self) -> None:
        rows, errors, _ = parse("2027-01-12")
        self.assertEqual(rows, [])
        self.assertTrue(
            any("2027-01-12" in e and "2027-01-11" in e for e in errors),
            errors,
        )
        rows, errors, _ = parse("2027-01-11")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["trigger_date"], "2027-01-11")


if __name__ == "__main__":
    unittest.main()
