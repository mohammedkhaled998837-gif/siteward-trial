"""NUL in an import file is named by line and field on any Python.

Hand calc: the file below has a quoted field spanning lines 2-3
and a NUL in ``site`` on physical line 4, so the one error names
Line 4 and site with U+0000. Python 3.10's csv reader would
refuse the whole file generically; the shared precheck in
importing_common is the only csv reader in the program, so no
import can bypass it.
"""

import unittest
from pathlib import Path

from siteward.importing_common import csv_records, nul_errors


class NulCsvPrecheckTests(unittest.TestCase):
    def test_nul_named_by_physical_line_and_field(self) -> None:
        text = 'employee_id,site,note\nW1,Quay,"first\nsecond"\nW2,Qu\x00ay,clean\n'
        records = csv_records(text)
        errors = nul_errors(records)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("Line 4", errors[0])
        self.assertIn("site", errors[0])
        self.assertIn("U+0000", errors[0])
        # The clean quoted field kept both lines whole.
        self.assertEqual(records[1][1][2], "first\nsecond")

    def test_only_shared_module_reads_csv(self) -> None:
        root = Path(__file__).resolve().parent.parent / "siteward"
        offenders = [
            str(path.relative_to(root))
            for path in sorted(root.rglob("*.py"))
            if path.name != "importing_common.py"
            and ("csv.reader" in path.read_text() or "DictReader" in path.read_text())
        ]
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
