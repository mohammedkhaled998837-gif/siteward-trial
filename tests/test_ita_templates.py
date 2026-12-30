import unittest

from siteward import ita_templates as tpl


class OfficialHeaderTests(unittest.TestCase):
    def test_300a_template_header_has_28_columns(self):
        self.assertEqual(len(tpl.OFFICIAL_300A_HEADER), 28)

    def test_300_301_template_header_has_24_columns(self):
        self.assertEqual(len(tpl.OFFICIAL_300_301_HEADER), 24)

    def test_exact_300a_match_passes(self):
        self.assertEqual(tpl.check_300a_header(tpl.OFFICIAL_300A_HEADER), [])

    def test_exact_300_301_match_passes(self):
        self.assertEqual(tpl.check_300_301_header(tpl.OFFICIAL_300_301_HEADER), [])

    def test_template_headers_match_spec_except_named_discrepancy(self):
        # Dec 2026 specification / checklist section 5 vs the template
        # file: the ONLY difference is column 2, spec "ein_number" vs
        # template "ein" (see KNOWN_DISCREPANCIES in ita_templates.py).
        diffs = tpl.compare_header(tpl.SPEC_300A_HEADER, tpl.OFFICIAL_300A_HEADER)
        self.assertEqual(
            diffs,
            [
                "column 2: generated 'ein_number', official 'ein'",
                "missing column 'ein' (official position 2)",
                "extra column 'ein_number' (generated position 2)",
            ],
        )
        self.assertEqual(len(tpl.KNOWN_DISCREPANCIES), 1)
        known = tpl.KNOWN_DISCREPANCIES[0]
        self.assertEqual(known["position"], 2)
        self.assertEqual(known["template_name"], "ein")
        self.assertEqual(known["specification_name"], "ein_number")

    def test_300_301_template_matches_spec_exactly(self):
        # Checklist section 6 / Dec 2026 specification: no discrepancy.
        self.assertEqual(
            tpl.compare_header(tpl.SPEC_300_301_HEADER, tpl.OFFICIAL_300_301_HEADER),
            [],
        )


class CompareHeaderTests(unittest.TestCase):
    def test_renamed_column_reported_by_position_and_name(self):
        header = list(tpl.OFFICIAL_300A_HEADER)
        header[1] = "ein_number"
        diffs = tpl.check_300a_header(header)
        self.assertIn("column 2: generated 'ein_number', official 'ein'", diffs)
        self.assertIn("missing column 'ein' (official position 2)", diffs)
        self.assertIn("extra column 'ein_number' (generated position 2)", diffs)

    def test_reordered_columns_reported_by_position(self):
        header = list(tpl.OFFICIAL_300_301_HEADER)
        header[2], header[3] = header[3], header[2]
        diffs = tpl.check_300_301_header(header)
        self.assertEqual(
            diffs,
            [
                "column 3: generated 'job_title', official 'case_number'",
                "column 4: generated 'case_number', official 'job_title'",
            ],
        )

    def test_missing_last_column_reported(self):
        header = list(tpl.OFFICIAL_300A_HEADER[:-1])
        diffs = tpl.check_300a_header(header)
        self.assertIn("column count: generated has 27, official has 28", diffs)
        self.assertIn("column 28: missing, official name is 'change_reason'", diffs)
        self.assertIn("missing column 'change_reason' (official position 28)", diffs)

    def test_missing_middle_column_named(self):
        header = [c for c in tpl.OFFICIAL_300_301_HEADER if c != "sex"]
        diffs = tpl.check_300_301_header(header)
        self.assertIn("column count: generated has 23, official has 24", diffs)
        self.assertIn("missing column 'sex' (official position 14)", diffs)

    def test_extra_column_reported(self):
        header = [*list(tpl.OFFICIAL_300_301_HEADER), "employee_name"]
        diffs = tpl.check_300_301_header(header)
        self.assertIn("column count: generated has 25, official has 24", diffs)
        self.assertIn(
            "column 25: extra column 'employee_name', official header ends at 24",
            diffs,
        )
        self.assertIn("extra column 'employee_name' (generated position 25)", diffs)

    def test_duplicate_column_reported_as_extra(self):
        header = list(tpl.OFFICIAL_300A_HEADER)
        header[2] = "ein"
        diffs = tpl.check_300a_header(header)
        self.assertIn("column 3: generated 'ein', official 'company_name'", diffs)
        self.assertIn("missing column 'company_name' (official position 3)", diffs)
        self.assertIn("extra column 'ein' (generated position 2)", diffs)

    def test_empty_header_reports_every_column_missing(self):
        diffs = tpl.check_300a_header([])
        self.assertIn("column count: generated has 0, official has 28", diffs)
        missing = [d for d in diffs if d.startswith("missing column")]
        self.assertEqual(len(missing), 28)


if __name__ == "__main__":
    unittest.main()
