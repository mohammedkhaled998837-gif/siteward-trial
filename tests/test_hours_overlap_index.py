import time
import unittest

from siteward.importing import parse_hours

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"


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
        # 50,000-row hours file measured 104-136 s with the all-periods scan
        # Distinct
        # workers never overlap, so an (employee, site) index makes this
        # linear; 20,000 rows took ~16 s before and must stay well under 5 s.
        n = 20_000
        lines = [HEADER.rstrip("\n")]
        lines += [
            f"E{i:06d},North Yard,2027-01-01,2027-01-31,160" for i in range(1, n + 1)
        ]
        # Planted overlap at the end, as in the dirty 50k fixture (line
        # 49999 there): E000002 already has January at North Yard.
        lines.append("E000002,North Yard,2027-01-15,2027-02-15,160")
        start = time.perf_counter()
        rows, errors, _d = parse_hours(
            "\n".join(lines),
            site_names={"North Yard"},
            employee_ids={f"E{i:06d}" for i in range(1, n + 1)},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        elapsed = time.perf_counter() - start
        self.assertEqual(len(rows), n)
        self.assertEqual(len(errors), 1)
        self.assertIn(
            f"Line {n + 2}: period 2027-01-15 to 2027-02-15 overlaps", errors[0]
        )
        self.assertLess(
            elapsed,
            5.0,
            f"parse_hours took {elapsed:.1f}s for {n} rows; "
            "overlap check must be indexed by (employee, site)",
        )


if __name__ == "__main__":
    unittest.main()
