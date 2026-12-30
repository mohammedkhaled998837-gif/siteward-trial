import unittest

from siteward.importing import parse_hours

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"


class CountingDate(str):
    """An ISO date string that counts comparisons made against it.

    The overlap check compares a row's period with each recorded
    period it scans (end < recorded_start, start > recorded_end);
    as a str subclass overriding the reflected comparisons, every
    such comparison lands here first. Counting comparisons proves
    the (employee, site) index without measuring seconds, which
    only measure how busy the machine was.
    """

    comparisons = 0

    def __lt__(self, other):
        CountingDate.comparisons += 1
        return super().__lt__(other)

    def __gt__(self, other):
        CountingDate.comparisons += 1
        return super().__gt__(other)


class HoursOverlapIndexTests(unittest.TestCase):
    def test_overlap_named_only_for_same_employee_and_site(self):
        text = HEADER + (
            "E1,North Yard,2027-01-15,2027-02-15,160\n"  # overlaps existing
            "E1,Harbor Yard,2027-01-15,2027-02-15,160\n"  # same worker, other site
            "E2,North Yard,2027-01-15,2027-02-15,160\n"  # other worker, same site
            "E3,North Yard,2027-02-01,2027-02-28,160\n"  # after existing period
        )
        rows, errors, _d = parse_hours(
            text,
            site_names={"North Yard", "Harbor Yard"},
            employee_ids={"E1", "E2", "E3"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
            existing_periods=[("E1", "North Yard", "2027-01-01", "2027-01-31")],
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(errors), 1)
        self.assertIn(
            "Line 2: period 2027-01-15 to 2027-02-15 overlaps "
            "hours already recorded for E1 (2027-01-01 to 2027-01-31)",
            errors[0],
        )

    def test_many_distinct_workers_do_not_scan_every_period(self):
        # Hand count: 20,000 recorded January periods, one per
        # worker E000001..E020000 at North Yard, then a file of
        # 20,000 different workers F000001..F020000 for the same
        # January. Distinct workers never overlap, so with the
        # (employee, site) index each file row's bucket is empty
        # and no recorded period is ever compared: 0 comparisons.
        # The planted last row repeats E000002 overlapping their
        # recorded January, comparing against that one period:
        # end 2027-02-15 < start 2027-01-01 is false and start
        # 2027-01-15 > end 2027-01-31 is false, 2 comparisons.
        # Total by hand: 2. An all-periods scan would compare
        # every row with every recorded period, about
        # 20,000 x 20,000 periods, and could not land on 2.
        n = 20_000
        existing = [
            (
                f"E{i:06d}",
                "North Yard",
                CountingDate("2027-01-01"),
                CountingDate("2027-01-31"),
            )
            for i in range(1, n + 1)
        ]
        lines = [HEADER.rstrip("\n")]
        lines += [
            f"F{i:06d},North Yard,2027-01-01,2027-01-31,160" for i in range(1, n + 1)
        ]
        # Planted overlap at the end, as in the dirty 50k fixture (line
        # 49999 there): E000002 already has January at North Yard.
        lines.append("E000002,North Yard,2027-01-15,2027-02-15,160")
        CountingDate.comparisons = 0
        rows, errors, _d = parse_hours(
            "\n".join(lines),
            site_names={"North Yard"},
            employee_ids={f"F{i:06d}" for i in range(1, n + 1)} | {"E000002"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
            existing_periods=existing,
        )
        self.assertEqual(len(rows), n)
        self.assertEqual(len(errors), 1)
        self.assertIn(
            f"Line {n + 2}: period 2027-01-15 to 2027-02-15 overlaps", errors[0]
        )
        self.assertEqual(
            CountingDate.comparisons,
            2,
            "overlap check must be indexed by (employee, site): "
            "only the planted row compares, against its own "
            "worker's one recorded period (2 comparisons)",
        )


if __name__ == "__main__":
    unittest.main()
