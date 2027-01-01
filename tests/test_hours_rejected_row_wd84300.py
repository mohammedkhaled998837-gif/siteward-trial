import unittest
from decimal import Decimal

from siteward.importing import parse_hours

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"


class HoursRejectedRowTests(unittest.TestCase):
    def test_refused_overlap_row_does_not_block_february(self):
        # Hand calculation: line 2 is January, 160h, valid. Line 3
        # (2026-01-15..02-15) overlaps line 2 on Jan 15-31 and is
        # refused. Line 4 is February, 152h; it does not overlap
        # line 2 (Jan 31 < Feb 1) and overlaps only the refused
        # line 3, which was never recorded. So the only error is
        # line 3, rows are lines 2 and 4, and 160 + 152 = 312h.
        text = HEADER + (
            "E1,Quay,2026-01-01,2026-01-31,160\n"
            "E1,Quay,2026-01-15,2026-02-15,160\n"
            "E1,Quay,2026-02-01,2026-02-28,152\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names={"Quay"},
            employee_ids={"E1"},
            existing_keys=set(),
            slash_format=None,
            grain="worker",
        )
        self.assertEqual(len(errors), 1)
        self.assertIn(
            "Line 3: period 2026-01-15 to 2026-02-15 overlaps "
            "hours already recorded for E1 (2026-01-01 to 2026-01-31)",
            errors[0],
        )
        self.assertEqual([row["line"] for row in rows], [2, 4])
        self.assertEqual(sum(Decimal(row["hours"]) for row in rows), Decimal("312"))

    def test_row_refused_before_hire_does_not_block_later_row(self):
        # Hand calculation: E1 hired 2026-01-15. Line 2 starts
        # 2026-01-01, before the hire date, and is refused whole.
        # Line 3 (2026-01-15..01-31, 88h) overlaps only the refused
        # line 2, so it stands: one error, rows = [line 3], 88h.
        text = HEADER + (
            "E1,Quay,2026-01-01,2026-01-31,160\nE1,Quay,2026-01-15,2026-01-31,88\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names={"Quay"},
            employee_ids={"E1"},
            existing_keys=set(),
            slash_format=None,
            grain="worker",
            hire_dates={"E1": "2026-01-15"},
        )
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2:", errors[0])
        self.assertEqual([row["line"] for row in rows], [3])
        self.assertEqual(Decimal(rows[0]["hours"]), Decimal("88"))

    def test_overlap_with_recorded_period_still_refused(self):
        # Hand calculation: January already recorded for E1 at
        # Quay. A February row overlapping it (Jan 15-Feb 15) is
        # refused by name; nothing is imported from the file.
        text = HEADER + "E1,Quay,2026-01-15,2026-02-15,160\n"
        rows, errors, _d = parse_hours(
            text,
            site_names={"Quay"},
            employee_ids={"E1"},
            existing_keys=set(),
            slash_format=None,
            grain="worker",
            existing_periods=[("E1", "Quay", "2026-01-01", "2026-01-31")],
        )
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2:", errors[0])
        self.assertIn("(2026-01-01 to 2026-01-31)", errors[0])


if __name__ == "__main__":
    unittest.main()
