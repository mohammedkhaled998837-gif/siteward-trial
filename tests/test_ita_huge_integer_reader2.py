"""ITA check: a written integer with thousands of digits.

Expected figures first: the sample 300A row (77 employees,
152152 hours) is accepted as 1 row. The same hours written with
5000 leading zeros are the same number, 152152, and still
accepted. Hours written as 5001 nines are not a count any
establishment can file; the check must refuse that line by name
and accept 0 rows, not crash converting it. The same for a
cases file whose dafw_num_away is 5000 zeros then 0: that is
zero days away, read as zero.
"""

import csv
import io
import unittest

from siteward.ita_check import check_ita_file
from siteward.ita_templates import OFFICIAL_300_301_HEADER, OFFICIAL_300A_HEADER

ROW_300A = {
    "establishment_name": "Plant 1",
    "ein": "256986325",
    "company_name": "ABC Company",
    "street_address": "123 Main St",
    "city": "Washington",
    "state": "DC",
    "zip": "20001",
    "naics_code": "112210",
    "industry_description": "Hog feedlots",
    "size": "21",
    "establishment_type": "1",
    "year_filing_for": "2024",
    "annual_average_employees": "77",
    "total_hours_worked": "152152",
    "no_injuries_illnesses": "1",
    "total_deaths": "0",
    "total_dafw_cases": "3",
    "total_djtr_cases": "1",
    "total_other_cases": "2",
    "total_dafw_days": "10",
    "total_djtr_days": "5",
    "total_injuries": "2",
    "total_skin_disorders": "1",
    "total_respiratory_conditions": "2",
    "total_poisonings": "0",
    "total_hearing_loss": "0",
    "total_other_illnesses": "1",
    "change_reason": "",
}

ROW_CASE = {
    "establishment_name": "Plant 1",
    "year_of_filing": "2024",
    "case_number": "1",
    "job_title": "Machinist",
    "date_of_incident": "9/2/2024",
    "incident_location": "Line A",
    "incident_description": "Fingertips amputated in stamping machine",
    "incident_outcome": "3",
    "dafw_num_away": "0",
    "djtr_num_tr": "10",
    "type_of_incident": "1",
    "date_of_birth": "2/2/1995",
    "date_of_hire": "3/3/2020",
    "sex": "M",
    "treatment_facility_type": "1",
    "treatment_in_patient": "0",
    "time_started_work": "8:00",
    "time_of_incident": "10:15",
    "time_unknown": "",
    "nar_before_incident": "Operating press",
    "nar_what_happened": "Hand caught in press",
    "nar_injury_illness": "Fingertips lost",
    "nar_object_substance": "Mechanical press",
    "date_of_death": "",
}


def csv_bytes(header, row):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerow([row[col] for col in header])
    return buf.getvalue().encode()


class ItaHugeIntegerReader2Tests(unittest.TestCase):
    def test_leading_zeros_same_number_accepted(self):
        row = dict(ROW_300A, total_hours_worked="0" * 5000 + "152152")
        result = check_ita_file(csv_bytes(OFFICIAL_300A_HEADER, row), "300a", "utf-8")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["accepted_rows"], 1)
        # Arabic-Indic zeros are the same padding, same number.
        row = dict(ROW_300A, total_hours_worked="\u0660" * 5000 + "152152")
        result = check_ita_file(csv_bytes(OFFICIAL_300A_HEADER, row), "300a", "utf-8")
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["accepted_rows"], 1)

    def test_thousands_of_nines_refused_by_name(self):
        row = dict(ROW_300A, total_hours_worked="9" * 5001)
        result = check_ita_file(csv_bytes(OFFICIAL_300A_HEADER, row), "300a", "utf-8")
        self.assertEqual(result["accepted_rows"], 0)
        self.assertTrue(
            any(
                "Line 2, total_hours_worked" in e and "too large" in e
                for e in result["errors"]
            ),
            result["errors"],
        )

    def test_cases_days_away_leading_zeros_read_as_zero(self):
        row = dict(ROW_CASE, dafw_num_away="0" * 5000 + "0")
        result = check_ita_file(
            csv_bytes(OFFICIAL_300_301_HEADER, row), "cases", "utf-8"
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["accepted_rows"], 1)


if __name__ == "__main__":
    unittest.main()
