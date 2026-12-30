"""Imported hours must not straddle a company's engagement end.

Hand expectation: W1's company SubCo ended its engagement
2027-01-15, mid-period. A January file (2027-01-01 to
2027-01-31, 160 hours) covers 16 days after the end, so it is
refused whole naming SubCo and 2027-01-15, with no row imported
— splitting the 160 hours at the end date would invent how many
fell on each side. The same worker's hours ending on the end
date (2027-01-01 to 2027-01-15, 80 hours) import normally.
"""

import unittest

from siteward.importing import parse_hours

HEADER = "employee_id,site,period_start,period_end,hours_worked\n"


class HoursPeriodStraddlesCompanyEndReader1Tests(unittest.TestCase):
    def parse(self, start: str, end: str, hours: str):
        return parse_hours(
            HEADER + f"W1,Quay,{start},{end},{hours}\n",
            site_names=["Quay"],
            employee_ids=["W1"],
            existing_keys=[],
            slash_format=None,
            grain="worker",
            worker_company_ended={"W1": ("SubCo", "2027-01-15")},
        )

    def test_straddling_period_refused_period_to_end_date_imports(self) -> None:
        rows, errors, _delimiter = self.parse("2027-01-01", "2027-01-31", "160")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("SubCo", errors[0])
        self.assertIn("2027-01-15", errors[0])

        rows, errors, _delimiter = self.parse("2027-01-01", "2027-01-15", "80")
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["hours"], "80")


if __name__ == "__main__":
    unittest.main()
