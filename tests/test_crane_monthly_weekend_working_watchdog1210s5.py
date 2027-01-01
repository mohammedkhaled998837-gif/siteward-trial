"""Crane monthly inspection due on a weekend is never lost.

Hand expectation: a crane plan item on the working calendar,
active 2027-01-01..2027-03-31 with monthly anchor 2027-01-02,
owes its monthly documented inspection on 2027-01-02 (Saturday),
2027-02-02 (Tuesday) and 2027-03-02 (Tuesday): 3 monthly dues,
each once. The shift dues stay Monday to Friday, but the monthly
due date stands as a plain monthly item's does; before the fix
the Saturday monthly was silently dropped and only 2 appeared.
"""

import unittest
from datetime import date

from siteward.rules import plan_dates


def item(kind: str, calendar: str, anchor: str) -> dict[str, str | int]:
    return {
        "active_from": "2027-01-01",
        "active_to": "2027-03-31",
        "frequency_kind": kind,
        "calendar": calendar,
        "shifts_per_day": 1,
        "weekday": 0,
        "anchor_date": anchor,
        "interval_days": 30,
    }


def monthly_dues(kind: str, calendar: str, anchor: str) -> list[str]:
    return [
        str(day)
        for day, shift in plan_dates(
            item(kind, calendar, anchor), date(2027, 1, 1), date(2027, 3, 31)
        )
        if shift == "monthly"
    ]


class CraneMonthlyWeekendWorkingTest(unittest.TestCase):
    def test_weekend_monthly_due_stands_on_working_calendar(self) -> None:
        self.assertEqual(
            monthly_dues("crane", "working", "2027-01-02"),
            ["2027-01-02", "2027-02-02", "2027-03-02"],
        )
        # Controls: calendar calendar and a Monday anchor already
        # owed the same three monthly dues, once each.
        self.assertEqual(
            monthly_dues("crane", "calendar", "2027-01-02"),
            ["2027-01-02", "2027-02-02", "2027-03-02"],
        )
        self.assertEqual(
            monthly_dues("crane", "working", "2027-01-04"),
            ["2027-01-04", "2027-02-04", "2027-03-04"],
        )
        # A plain monthly item on the working calendar already
        # keeps its weekend due date.
        self.assertEqual(
            [
                str(day)
                for day, _shift in plan_dates(
                    item("monthly", "working", "2027-01-02"),
                    date(2027, 1, 1),
                    date(2027, 3, 31),
                )
            ],
            ["2027-01-02", "2027-02-02", "2027-03-02"],
        )


if __name__ == "__main__":
    unittest.main()
