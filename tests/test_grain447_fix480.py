"""Breaker447 defect 2: mixing hours grains double-counts silently.

Worker-grain January 200+200=400 (TRIR 500.00), then the setting was
switched to site grain and a site-total January 400 imported with no
warning: the month became 800 hours, TRIR 250.00. A site total and
per-worker rows for the same site and overlapping period are the same
hours supplied twice, whichever grain arrives second.
"""

import unittest

from siteward.importing import parse_hours

WORKER_HEADER = "employee_id,site,period_start,period_end,hours_worked\n"
SITE_HEADER = "site,period_start,period_end,hours_worked\n"


class GrainMixingTests(unittest.TestCase):
    def test_site_total_over_worker_rows_refused_named(self):
        rows, errors, _d = parse_hours(
            SITE_HEADER + "Alpha480,2036-01-01,2036-01-31,400\n",
            site_names={"Alpha480"},
            employee_ids={"W480-01", "W480-02"},
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
            existing_periods=[
                ("W480-01", "Alpha480", "2036-01-01", "2036-01-31"),
                ("W480-02", "Alpha480", "2036-01-01", "2036-01-31"),
            ],
        )
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("Line 2", errors[0])
        self.assertIn("Alpha480", errors[0])
        self.assertIn("per worker", errors[0])
        self.assertIn("twice", errors[0])

    def test_worker_rows_over_site_total_refused_named(self):
        rows, errors, _d = parse_hours(
            WORKER_HEADER
            + "W480-01,Alpha480,2036-01-01,2036-01-31,200\n"
            + "W480-02,Alpha480,2036-01-01,2036-01-31,200\n",
            site_names={"Alpha480"},
            employee_ids={"W480-01", "W480-02"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
            existing_periods=[("", "Alpha480", "2036-01-01", "2036-01-31")],
        )
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 2)
        for line, error in zip((2, 3), errors, strict=True):
            self.assertIn(f"Line {line}", error)
            self.assertIn("site total", error)
            self.assertIn("twice", error)

    def test_partial_overlap_across_grains_refused(self):
        rows, errors, _d = parse_hours(
            SITE_HEADER + "Alpha480,2036-01-15,2036-02-15,400\n",
            site_names={"Alpha480"},
            employee_ids={"W480-01"},
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
            existing_periods=[("W480-01", "Alpha480", "2036-01-01", "2036-01-31")],
        )
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)
        self.assertIn("2036-01-01 to 2036-01-31", errors[0])

    def test_grain_switch_for_a_new_period_still_imports(self):
        # January per worker, February as a site total: a real switch of
        # supply, no overlap, nothing counted twice.
        rows, errors, _d = parse_hours(
            SITE_HEADER + "Alpha480,2036-02-01,2036-02-29,400\n",
            site_names={"Alpha480"},
            employee_ids={"W480-01"},
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
            existing_periods=[("W480-01", "Alpha480", "2036-01-01", "2036-01-31")],
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["hours"], "400")

    def test_other_site_worker_rows_do_not_block_site_total(self):
        rows, errors, _d = parse_hours(
            SITE_HEADER + "Alpha480,2036-01-01,2036-01-31,400\n",
            site_names={"Alpha480", "Beta480"},
            employee_ids={"W480-01"},
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
            existing_periods=[("W480-01", "Beta480", "2036-01-01", "2036-01-31")],
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
