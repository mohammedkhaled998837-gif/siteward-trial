"""A far-future training date is refused by name, not a crash.

Hand calc: today 2026-12-30. A training_date of 9999-12-31 is far
more than 3660 days ahead, so the ten-year typo guard refuses it by
line and nothing imports; expiry the same day is 0 days after
training, inside the 3660-day expiry guard. Building
9999-12-31 + 3660 days overflows the calendar (OverflowError), so
the expiry comparison must not build that date.
Boundary kept: 2026-01-01 to 2037-01-01 is 4018 days
(11 x 365 + leap days 2028, 2032, 2036), over 3660, refused naming
3660; 2026-01-01 to 2029-01-01 is 1096 days, inside, imports.
"""

import unittest
from datetime import date

from siteward.importing_training import parse_training

HEADER = (
    "record_id,worker_id,topic,standard,training_date,"
    "trainer_or_evaluator,expiry_kind,expiry_or_review_date,"
    "trigger_event,trigger_date,evidence"
)


def parse(training_date: str, expiry: str) -> tuple[list[dict[str, str]], list[str]]:
    row = (
        f"R1,W1,Fall protection,1926.503,{training_date},Mona,"
        f"card_expiry,{expiry},,,card seen"
    )
    rows, errors, _delimiter = parse_training(
        HEADER + "\n" + row,
        worker_ids=["W1"],
        existing_ids=[],
        slash_format=None,
        today=date(2026, 12, 30),
    )
    return rows, errors


class TrainingFarFutureReader1Tests(unittest.TestCase):
    def test_year_9999_refused_by_name_not_crash(self):
        rows, errors = parse("9999-12-31", "9999-12-31")
        self.assertEqual(rows, [])
        self.assertTrue(
            any("training_date 9999-12-31" in error for error in errors), errors
        )

    def test_expiry_over_3660_days_still_refused_by_name(self):
        rows, errors = parse("2026-01-01", "2037-01-01")
        self.assertEqual(rows, [])
        self.assertTrue(any("3660" in error for error in errors), errors)

    def test_expiry_inside_3660_days_imports(self):
        rows, errors = parse("2026-01-01", "2029-01-01")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
