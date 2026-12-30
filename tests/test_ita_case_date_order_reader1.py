"""ITA cases check: impossible date order typed in another program.

Hand expectation: the sample case (incident 9/2/2024, born
2/2/1995, hired 3/3/2020) is accepted as 1 row. The same row
with one year typed a year late in date_of_hire (3/3/2025, after
the incident) is refused by name and accepts 0 rows; likewise a
birth date after the incident, a hire date before the birth
date, and a death date before the incident. Hired the same day
as the incident (9/2/2024) stays accepted.
"""

import unittest

from siteward.ita_check import check_ita_file
from siteward.ita_templates import OFFICIAL_300_301_HEADER
from tests.test_ita_huge_integer_reader2 import ROW_CASE, csv_bytes


def check(**over):
    return check_ita_file(
        csv_bytes(OFFICIAL_300_301_HEADER, dict(ROW_CASE, **over)),
        "cases",
        "utf-8",
    )


class ItaCaseDateOrderReader1Tests(unittest.TestCase):
    def test_impossible_date_order_refused_by_name(self):
        clean = check()
        self.assertEqual(clean["errors"], [])
        self.assertEqual(clean["accepted_rows"], 1)
        same_day_hire = check(date_of_hire="9/2/2024")
        self.assertEqual(same_day_hire["errors"], [])
        self.assertEqual(same_day_hire["accepted_rows"], 1)
        for over, col in (
            ({"date_of_hire": "3/3/2025"}, "date_of_hire"),
            ({"date_of_birth": "2/2/2025"}, "date_of_birth"),
            (
                {"date_of_birth": "2/2/1995", "date_of_hire": "3/3/1990"},
                "date_of_hire",
            ),
            (
                {
                    "incident_outcome": "1",
                    "djtr_num_tr": "0",
                    "date_of_death": "9/1/2024",
                },
                "date_of_death",
            ),
        ):
            result = check(**over)
            self.assertEqual(result["accepted_rows"], 0, over)
            self.assertTrue(
                any(col in e and "Line 2" in e for e in result["errors"]),
                (over, result["errors"]),
            )


if __name__ == "__main__":
    unittest.main()
