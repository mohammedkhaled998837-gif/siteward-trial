import unittest

from siteward.importing import parse_roster

SITES = {"North Yard"}


class PipeDelimiterTests(unittest.TestCase):
    def test_pipe_delimited_roster_names_the_delimiter(self):
        text = (
            "employee_id|full_name|job_title|site|hire_date|employment_type\n"
            "E1|Jane Smith|Foreman|North Yard|2025-01-05|employee\n"
        )
        rows, errors, _d = parse_roster(text, site_names=SITES, slash_format="DMY")
        self.assertEqual(rows, [])
        joined = "\n".join(errors)
        self.assertIn("delimiter", joined.lower())
        self.assertIn("pipe", joined.lower())
        self.assertIn("comma", joined.lower())
        self.assertIn("semicolon", joined.lower())


if __name__ == "__main__":
    unittest.main()
