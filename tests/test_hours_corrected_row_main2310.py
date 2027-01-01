import unittest
from decimal import Decimal

from siteward.importing import ImportRow, parse_hours

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"


def parse(text: str, sites: set[str]) -> tuple[list[ImportRow], list[str], str]:
    return parse_hours(
        text,
        site_names=sites,
        employee_ids={"E1"},
        existing_keys=set(),
        slash_format=None,
        grain="worker",
    )


class HoursCorrectedRowTests(unittest.TestCase):
    def test_row_refused_over_cap_does_not_eat_its_correction(self) -> None:
        # Hand calculation: January has 31 days, so one worker's cap
        # is 31 x 24 = 744 hours. Line 2 (800h) is over the cap and
        # refused; it was never recorded. Line 3 is the corrected
        # row for the same period at 160h and must stand: one error
        # (line 2 only), rows = [line 3], total 160h.
        text = HEADER + (
            "E1,Quay,2026-01-01,2026-01-31,800\nE1,Quay,2026-01-01,2026-01-31,160\n"
        )
        rows, errors, _d = parse(text, {"Quay"})
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2:", errors[0])
        self.assertIn("744", errors[0])
        self.assertEqual([row["line"] for row in rows], [3])
        self.assertEqual(sum(Decimal(row["hours"]) for row in rows), Decimal("160"))

    def test_row_refused_across_sites_does_not_eat_its_correction(self) -> None:
        # Hand calculation: February 2026 has 28 days, cap across
        # all sites 28 x 24 = 672 hours. Line 2 Quay 600h stands.
        # Line 3 Yard 600h would total 600 + 600 = 1200 > 672 and
        # is refused. Line 4 Yard 72h totals 600 + 72 = 672 exactly
        # and must stand: one error (line 3 only), rows = lines 2
        # and 4, total 672h.
        text = HEADER + (
            "E1,Quay,2026-02-01,2026-02-28,600\n"
            "E1,Yard,2026-02-01,2026-02-28,600\n"
            "E1,Yard,2026-02-01,2026-02-28,72\n"
        )
        rows, errors, _d = parse(text, {"Quay", "Yard"})
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 3:", errors[0])
        self.assertIn("1200", errors[0])
        self.assertEqual([row["line"] for row in rows], [2, 4])
        self.assertEqual(sum(Decimal(row["hours"]) for row in rows), Decimal("672"))

    def test_identical_valid_rows_still_duplicate(self) -> None:
        # Hand calculation: 160h in January is under the 744h cap,
        # so line 2 stands and the identical line 3 is a duplicate:
        # one error naming line 3, rows = [line 2], total 160h.
        text = HEADER + (
            "E1,Quay,2026-01-01,2026-01-31,160\nE1,Quay,2026-01-01,2026-01-31,160\n"
        )
        rows, errors, _d = parse(text, {"Quay"})
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 3: duplicate hours row", errors[0])
        self.assertEqual([row["line"] for row in rows], [2])
        self.assertEqual(sum(Decimal(row["hours"]) for row in rows), Decimal("160"))


if __name__ == "__main__":
    unittest.main()
