import unittest

from siteward.importing import parse_hours, parse_roster

SITES = {"North Yard", "الموقع الشمالي"}


class RosterTests(unittest.TestCase):
    def test_arabic_and_two_date_formats(self):
        text = (
            "employee_id,full_name,job_title,site,hire_date,employment_type\n"
            "E1,أحمد سامي,Carpenter,الموقع الشمالي,2025-01-05,employee\n"
            'E2,"Smith, Jane",Foreman,North Yard,06/01/2025,employee\n'
        )
        rows, errors, _d = parse_roster(text, site_names=SITES, slash_format="DMY")
        self.assertEqual(errors, [])
        self.assertEqual(rows[0]["hire_date"], "2025-01-05")
        self.assertEqual(rows[1]["hire_date"], "2025-01-06")  # DMY chosen
        self.assertEqual(rows[1]["full_name"], "Smith, Jane")

    def test_all_errors_at_once_with_lines(self):
        text = (
            "employee_id,full_name,job_title,site,hire_date,employment_type\n"
            "E1,,Carpenter,North Yard,2025-01-05,employee\n"
            "E1,Duplicate,Carpenter,Nowhere,not-a-date,employee\n"
            "E3,Ok Person,Rigger,North Yard,2025-02-01,subcontractor\n"
        )
        rows, errors, _d = parse_roster(text, site_names=SITES, slash_format="DMY")
        self.assertEqual(len(rows), 1)
        joined = "\n".join(errors)
        self.assertIn("Line 2: full_name is missing", joined)
        self.assertIn("Line 3: employee_id 'E1' is duplicated", joined)
        self.assertIn("Line 3: site 'Nowhere'", joined)
        self.assertIn("Line 3: hire_date 'not-a-date'", joined)

    def test_slash_date_not_guessed_without_format(self):
        text = (
            "employee_id,full_name,job_title,site,hire_date,employment_type\n"
            "E1,A Person,Carpenter,North Yard,05/01/2025,employee\n"
        )
        rows, errors, _d = parse_roster(text, site_names=SITES, slash_format="")
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 1)


class HoursTests(unittest.TestCase):
    def test_duplicate_unknown_and_bad_hours(self):
        text = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "E1,North Yard,2026-01-01,2026-01-31,160\n"
            "E1,North Yard,2026-01-01,2026-01-31,160\n"
            "E9,North Yard,2026-01-01,2026-01-31,-5\n"
            "E2,North Yard,2026-01-31,2026-01-01,abc\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names=SITES,
            employee_ids={"E1", "E2"},
            existing_keys=set(),
            slash_format="DMY",
            grain="worker",
        )
        self.assertEqual(len(rows), 1)
        joined = "\n".join(errors)
        self.assertIn("Line 3: duplicate hours row", joined)
        self.assertIn("Line 4: employee_id 'E9' is not in the roster", joined)
        self.assertIn("Line 4: hours_worked '-5' is not a plain number", joined)
        self.assertIn("Line 5: period_end", joined)
        self.assertIn("Line 5: hours_worked 'abc' is not a plain number", joined)

    def test_already_imported_is_an_error(self):
        text = (
            "employee_id,site,period_start,period_end,hours_worked\n"
            "E1,North Yard,2026-01-01,2026-01-31,160\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names=SITES,
            employee_ids={"E1"},
            existing_keys={("E1", "North Yard", "2026-01-01", "2026-01-31")},
            slash_format="DMY",
            grain="worker",
        )
        self.assertEqual(rows, [])
        self.assertIn("already imported", errors[0])


if __name__ == "__main__":
    unittest.main()
