"""Arabic-Indic zero is still zero days.

Expected first: an interval must be at least 1 day, so "0",
the Arabic-Indic zero, the extended Arabic-Indic zero, and
two Arabic zeros are all refused by name; Arabic-Indic one
and seven are accepted exactly like ASCII 1 and 7, and a
superscript two is not a whole number of days.
"""

import unittest

from siteward.pages.common import interval_days_errors


def errors(value: str) -> list[str]:
    return interval_days_errors(
        value, "2026-01-01", "check_interval_days", "next check due date", ""
    )


class IntervalArabicZeroTest(unittest.TestCase):
    def test_zero_in_any_digit_script_is_refused_by_name(self) -> None:
        for value in ("0", "٠", "۰", "٠٠", "٠0"):
            with self.subTest(value=value):
                result = errors(value)
                self.assertEqual(len(result), 1)
                self.assertIn("at least 1", result[0])
                self.assertIn(value, result[0])

    def test_arabic_digits_at_least_one_still_accepted(self) -> None:
        self.assertEqual(errors("١"), [])
        self.assertEqual(errors("٧"), [])
        self.assertEqual(errors("٠٧"), [])

    def test_superscript_is_not_a_whole_number_of_days(self) -> None:
        result = errors("²")
        self.assertEqual(len(result), 1)
        self.assertIn("at least 1", result[0])


if __name__ == "__main__":
    unittest.main()
