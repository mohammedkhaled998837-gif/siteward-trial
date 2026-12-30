"""Monthly plan anchored on the 31st still falls due every month.

Hand expectation: a monthly inspection first due 2027-01-31 is
due 12 times in 2027 -- on the 31st where the month has one and
on the month's last day where it does not (2027-02-28,
2027-04-30, 2027-06-30, 2027-09-30, 2027-11-30). Before the
fix only 7 dues appeared and February had none at all; the
crane monthly documented inspection anchored 2027-01-31
likewise had no February monthly due.
"""

import unittest
from datetime import date

from siteward.rules import plan_dates


def item(kind):
    return {
        "active_from": "2027-01-01",
        "active_to": "2027-12-31",
        "frequency_kind": kind,
        "calendar": "calendar",
        "shifts_per_day": 1,
        "weekday": 0,
        "anchor_date": "2027-01-31",
        "interval_days": 30,
    }


class MonthlyAnchorMonthEndTest(unittest.TestCase):
    def test_monthly_31st_due_every_month(self):
        dues = [
            str(day)
            for day, _shift in plan_dates(
                item("monthly"), date(2027, 1, 1), date(2027, 12, 31)
            )
        ]
        self.assertEqual(
            dues,
            [
                "2027-01-31",
                "2027-02-28",
                "2027-03-31",
                "2027-04-30",
                "2027-05-31",
                "2027-06-30",
                "2027-07-31",
                "2027-08-31",
                "2027-09-30",
                "2027-10-31",
                "2027-11-30",
                "2027-12-31",
            ],
        )
        crane = [
            str(day)
            for day, shift in plan_dates(
                item("crane"), date(2027, 2, 1), date(2027, 2, 28)
            )
            if shift == "monthly"
        ]
        self.assertEqual(crane, ["2027-02-28"])


if __name__ == "__main__":
    unittest.main()
