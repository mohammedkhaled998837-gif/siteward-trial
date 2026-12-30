import unittest
from decimal import Decimal

from siteward.rules import counted_days, decide, incidence_rate


class DecideTests(unittest.TestCase):
    def test_days_away_recordable_h(self):
        d = decide(new_case=True, work_related=True, days_away=3)
        self.assertTrue(d.recordable)
        self.assertEqual(d.outcome, "H")
        self.assertIn("1904.7(b)(3)", d.reasons[0])

    def test_medical_beyond_first_aid_other(self):
        d = decide(new_case=True, work_related=True, medical_beyond_first_aid=True)
        self.assertTrue(d.recordable)
        self.assertEqual(d.outcome, "J")

    def test_first_aid_only_not_recordable(self):
        d = decide(new_case=True, work_related=True)
        self.assertFalse(d.recordable)
        self.assertIn("first-aid list", d.reasons[0])

    def test_not_work_related_exception_named(self):
        d = decide(
            new_case=True,
            work_related=False,
            work_related_exception="eating",
            days_away=2,
        )
        self.assertFalse(d.recordable)
        self.assertIn("1904.5", d.reasons[0])

    def test_not_new_case(self):
        d = decide(new_case=False, work_related=True, death=True)
        self.assertFalse(d.recordable)
        self.assertIn("1904.6", d.reasons[0])

    def test_death_outranks_days_away(self):
        d = decide(
            new_case=True, work_related=True, death=True, days_away=5, restricted=True
        )
        self.assertEqual(d.outcome, "G")

    def test_restriction_outcome_i_and_special_criterion(self):
        d = decide(
            new_case=True, work_related=True, restricted=True, restriction_days=4
        )
        self.assertEqual(d.outcome, "I")
        d2 = decide(new_case=True, work_related=True, special_criterion="needlestick")
        self.assertTrue(d2.recordable)
        self.assertIn("1904.8", d2.reasons[0])

    def test_day_cap(self):
        self.assertEqual(counted_days(200), 180)
        self.assertEqual(counted_days(12), 12)


class RateTests(unittest.TestCase):
    def test_bls_example(self):
        # BLS worked example: 7 cases, 400,000 hours -> 3.5
        self.assertEqual(incidence_rate(7, 400000), Decimal("3.5"))
        self.assertEqual(incidence_rate(3, 400000), Decimal("1.5"))

    def test_no_hours_no_rate(self):
        self.assertIsNone(incidence_rate(2, 0))


if __name__ == "__main__":
    unittest.main()
