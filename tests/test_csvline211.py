import unittest

from siteward import importing

HEADER = "employee_id,full_name,job_title,site,hire_date,employment_type\n"


def roster(text):
    return importing.parse_roster(text, site_names={"Yard211"}, slash_format="DMY")


class CsvPhysicalLineTest(unittest.TestCase):
    def test_blank_before_header_and_multiline_row(self):
        # Physical lines: 1 blank, 2 header, 3-4 quoted multiline
        # valid row, 5 bad row. Breaker4 B2 reported the bad row as
        # Line 3 and, with the leading blank, called the whole file
        # empty with no header.
        # Fixture moved, assertions unchanged: the multiline field
        # was the worker name, but a newline inside a roster name
        # is now refused by line as a control character. The site
        # field resolves by identity, so "Yard\n211" is the stored
        # "Yard 211" and the row stays valid across two lines.
        rows, errors, _d = importing.parse_roster(
            "\n"
            + HEADER
            + 'W211,Multi Line211,Welder,"Yard\n211",2026-05-04,employee\n'
            + "W212,,Welder,Nowhere211,not-a-date,employee\n",
            site_names={"Yard 211"},
            slash_format="DMY",
        )
        self.assertEqual([r["line"] for r in rows], [3])
        self.assertTrue(errors)
        self.assertTrue(all(e.startswith("Line 5:") for e in errors), errors)

    def test_blank_lines_between_rows_shift_line_numbers(self):
        rows, errors, _d = roster(
            HEADER
            + "W211,A211,Welder,Yard211,2026-05-04,employee\n"
            + "\n\n"
            + "W211,B211,Welder,Yard211,2026-05-04,employee\n"
        )
        self.assertEqual([r["line"] for r in rows], [2])
        self.assertEqual(
            errors,
            [
                (
                    "Line 5: employee_id 'W211' is duplicated "
                    "(first on line 2 as 'W211'; spelling variants of "
                    "one ID are one worker)."
                )
            ],
        )

    def test_header_errors_name_the_physical_header_line(self):
        _rows, errors, _d = roster("\n\nemployee_id,full_name\nW211,A211\n")
        self.assertTrue(errors)
        self.assertTrue(all(e.startswith("Line 3:") for e in errors), errors)

    def test_pipe_header_after_blank_names_its_line(self):
        _rows, errors, _d = roster("\nemployee_id|full_name\nW211|A211\n")
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("Line 2: unsupported delimiter"), errors)

    def test_truly_empty_file_still_named_empty(self):
        for text in ("", "\n\n  \n"):
            _rows, errors, _d = roster(text)
            self.assertEqual(errors, ["Line 1: the file is empty — no header row."])

    def test_hours_share_physical_lines(self):
        rows, errors, _d = importing.parse_hours(
            "\nsite,period_start,period_end,hours_worked\n"
            "\n"
            "Yard211,2027-01-01,2027-01-31,100\n"
            "Yard211,2027-02-01,2027-02-28,-5\n",
            site_names={"Yard211"},
            employee_ids=set(),
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
        )
        self.assertEqual([r["line"] for r in rows], [4])
        self.assertEqual(len(errors), 1)
        self.assertTrue(
            errors[0].startswith("Line 5: hours_worked '-5' is not a plain number"),
            errors,
        )


if __name__ == "__main__":
    unittest.main()
