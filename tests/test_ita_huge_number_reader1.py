"""A huge written count in a received ITA file is refused, not a crash.

Expected figures first: the sample 300A row (77 employees, 152152
hours, 152152 / 77 = 1976.0... inside 500..8760; case totals
0+3+1+2 = 6 and type totals 2+1+2+0+0+1 = 6) checks clean and
1 row is accepted. The same row with total_deaths written as 5000
digits, or total_hours_worked as 400 digits, is refused by name
with 0 accepted; neither may crash the check. A cases row whose
dafw_num_away is 5000 digits with outcome 3 (not days away) is
refused naming dafw_num_away, 0 accepted, no crash.
"""

import csv
import io
import unittest

from siteward.ita_check import check_ita_file
from siteward.ita_templates import OFFICIAL_300_301_HEADER, OFFICIAL_300A_HEADER


def csv_bytes(header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def row300a(**over):
    row = [
        "Plant 1",
        "256986325",
        "ABC Company",
        "123 Main St",
        "Washington",
        "DC",
        "20001",
        "112210",
        "Hog feedlots",
        "21",
        "1",
        "2024",
        "77",
        "152152",
        "1",
        "0",
        "3",
        "1",
        "2",
        "10",
        "5",
        "2",
        "1",
        "2",
        "0",
        "0",
        "1",
        "",
    ]
    for key, value in over.items():
        row[OFFICIAL_300A_HEADER.index(key)] = value
    return row


def rowcase(**over):
    row = [
        "Plant 1",
        "2024",
        "1",
        "Machinist",
        "9/2/2024",
        "Line A",
        "Fingertips amputated in stamping machine",
        "3",
        "0",
        "10",
        "1",
        "2/2/1995",
        "3/3/2020",
        "M",
        "1",
        "0",
        "8:00",
        "10:15",
        "",
        "Operating press",
        "Hand caught in press",
        "Fingertips lost",
        "Mechanical press",
        "",
    ]
    for key, value in over.items():
        row[OFFICIAL_300_301_HEADER.index(key)] = value
    return row


class ItaHugeNumberTest(unittest.TestCase):
    def test_sample_row_accepted(self):
        result = check_ita_file(
            csv_bytes(OFFICIAL_300A_HEADER, [row300a()]), "300a", "utf-8"
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["accepted_rows"], 1)

    def test_huge_count_refused_by_name(self):
        result = check_ita_file(
            csv_bytes(OFFICIAL_300A_HEADER, [row300a(total_deaths="9" * 5000)]),
            "300a",
            "utf-8",
        )
        self.assertEqual(result["accepted_rows"], 0)
        self.assertTrue(
            any("total_deaths" in e for e in result["errors"]), result["errors"]
        )

    def test_huge_hours_refused_by_name(self):
        result = check_ita_file(
            csv_bytes(OFFICIAL_300A_HEADER, [row300a(total_hours_worked="9" * 400)]),
            "300a",
            "utf-8",
        )
        self.assertEqual(result["accepted_rows"], 0)
        self.assertTrue(
            any("total_hours_worked" in e for e in result["errors"]),
            result["errors"],
        )

    def test_huge_days_away_refused_by_name(self):
        result = check_ita_file(
            csv_bytes(OFFICIAL_300_301_HEADER, [rowcase(dafw_num_away="9" * 5000)]),
            "cases",
            "utf-8",
        )
        self.assertEqual(result["accepted_rows"], 0)
        self.assertTrue(
            any("dafw_num_away" in e for e in result["errors"]), result["errors"]
        )


if __name__ == "__main__":
    unittest.main()
