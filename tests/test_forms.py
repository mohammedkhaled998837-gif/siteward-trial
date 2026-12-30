import csv
import io
import unittest

from siteward import forms as formlib

SITE = {
    "name": "Riverside Tower",
    "ein_number": "12-3456789",
    "street_address": "1 River Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "industry_description": "Commercial building construction",
    "size_code": "21",
    "establishment_type": "1",
}
SUMMARY = {"annual_average_employees": "24", "total_hours_worked": "46088"}
TOTALS = {
    "G": 0,
    "H": 1,
    "I": 0,
    "J": 2,
    "K": 5,
    "L": 3,
    "M1": 2,
    "M2": 0,
    "M3": 0,
    "M4": 0,
    "M5": 1,
    "M6": 0,
    "total_cases": 3,
}


class ItaTests(unittest.TestCase):
    def test_300a_header_and_row_match_specification(self):
        text = formlib.ita_300a_csv(SITE, "Test Co", 2026, SUMMARY, TOTALS)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(list(rows[0].keys()), list(formlib.ITA_300A_COLUMNS))
        row = rows[0]
        self.assertEqual(row["ein"], "123456789")  # dashes removed
        self.assertEqual(row["no_injuries_illnesses"], "1")
        self.assertEqual(row["total_dafw_cases"], "1")
        self.assertEqual(row["total_other_cases"], "2")
        self.assertEqual(row["total_dafw_days"], "5")
        self.assertEqual(row["total_djtr_days"], "3")
        self.assertEqual(row["total_hearing_loss"], "1")
        self.assertEqual(row["year_filing_for"], "2026")

    def test_zero_cases_no_injuries_code_2(self):
        totals = dict(TOTALS, H=0, J=0, K=0, L=0, M1=0, M5=0, total_cases=0)
        text = formlib.ita_300a_csv(SITE, "Test Co", 2026, SUMMARY, totals)
        row = next(iter(csv.DictReader(io.StringIO(text))))
        self.assertEqual(row["no_injuries_illnesses"], "2")

    def test_validation_reports_everything_at_once(self):
        bad_site = dict(
            SITE,
            ein_number="123",
            street_address="PO Box 9",
            state="Illinois",
            zip="6270",
            naics_code="23622",
            size_code="",
            establishment_type="",
        )
        errors = formlib.validate_establishment(bad_site, "", None)
        joined = " ".join(errors)
        for phrase in (
            "EIN",
            "Company",
            "PO Box",
            "State",
            "ZIP",
            "NAICS",
            "size",
            "type",
            "Annual average",
        ):
            self.assertIn(phrase, joined)

    def test_case_csv_outcome_codes_and_dates(self):
        case = {
            "id": 1,
            "case_number": "2026-01",
            "job_title": "Carpenter",
            "incident_date": "2026-02-03",
            "location": "Level 3",
            "description": "Sprained ankle",
            "body_part": "right ankle",
            "outcome": "H",
            "days_away": 5,
            "restriction_days": 3,
            "case_type": "injury",
            "date_of_birth": "1990-08-23",
            "hire_date": "2024-01-05",
            "sex": "M",
            "treated_in_er": 0,
            "inpatient": 0,
            "time_began_work": "07:00",
            "incident_time": "09:40",
            "nar_before": "Descending a ladder",
            "nar_what_happened": "Slipped on a rung",
            "nar_injury": "Sprained right ankle",
            "object_substance": "Ladder",
            "date_of_death": "",
            "death": 0,
        }
        self.assertEqual(formlib.validate_cases_for_ita([case]), [])
        text = formlib.ita_cases_csv(SITE, 2026, [case])
        row = next(iter(csv.DictReader(io.StringIO(text))))
        self.assertEqual(list(row.keys()), list(formlib.ITA_CASE_COLUMNS))
        self.assertEqual(row["incident_outcome"], "2")
        self.assertEqual(row["dafw_num_away"], "5")
        self.assertEqual(row["djtr_num_tr"], "3")
        self.assertEqual(row["date_of_incident"], "02/03/2026")
        self.assertEqual(row["type_of_incident"], "1")
        self.assertEqual(
            row["incident_description"], "Sprained ankle — right ankle — Ladder"
        )


if __name__ == "__main__":
    unittest.main()
