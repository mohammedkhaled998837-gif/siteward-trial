"""ITA check kind/encoding choices are read as typed.

The kind and encoding selects are closed choices: a value the form
never offered is refused naming the field and the typed value, and a
control character around a clean choice is refused naming its
U+XXXX code. Either way 0 rows are accepted and nothing is written.
Empty stays the required-choice refusal; clean choices check as
before.
"""

import os
import tempfile
import unittest

from siteward.ita_templates import OFFICIAL_300_301_HEADER, OFFICIAL_300A_HEADER
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_ita_check import csv_bytes, row300a, rowcase


class ItaCheckChoiceTypedTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.client = Client(SitewardApp(self.db))
        self.data300a = csv_bytes(OFFICIAL_300A_HEADER, [row300a()])
        self.datacases = csv_bytes(OFFICIAL_300_301_HEADER, [rowcase()])

    def check(self, data, kind="300a", encoding="utf-8"):
        fields = {"kind": kind, "encoding": encoding}
        return self.client.post("/ita/check", fields, {"file": ("f.csv", data)})

    def test_poisoned_kind_refused_by_name_zero_accepted(self):
        for kind, named in (
            ("banana", "File kind &#x27;banana&#x27; is not one of"),
            ("300A", "File kind &#x27;300A&#x27; is not one of"),
            ("\x0b300a", "File kind contains control character U+000B"),
            ("cases\x85", "File kind contains control character U+0085"),
            ("<script>2643", "File kind &#x27;&lt;script&gt;2643&#x27; is not one of"),
        ):
            _s, _h, body = self.check(self.data300a, kind=kind)
            self.assertIn(named, body, kind)
            self.assertIn("Accepted rows: 0", body, kind)
        _s, _h, body = self.check(self.data300a, kind="")
        self.assertIn("Choose the file kind", body)
        self.assertIn("Accepted rows: 0", body)

    def test_poisoned_encoding_refused_by_name_zero_accepted(self):
        for encoding, named in (
            ("banana", "File encoding &#x27;banana&#x27; is not one of"),
            ("UTF-8", "File encoding &#x27;UTF-8&#x27; is not one of"),
            ("\x85utf-8", "File encoding contains control character U+0085"),
            (
                "windows-1256\x0c",
                "File encoding contains control character U+000C",
            ),
            (
                "<script>2643",
                "File encoding &#x27;&lt;script&gt;2643&#x27; is not one of",
            ),
        ):
            _s, _h, body = self.check(self.data300a, encoding=encoding)
            self.assertIn(named, body, encoding)
            self.assertIn("Accepted rows: 0", body, encoding)
        _s, _h, body = self.check(self.data300a, encoding="")
        self.assertIn("Choose the file encoding", body)
        self.assertIn("Accepted rows: 0", body)

    def test_clean_choices_accept_one_row(self):
        _s, _h, body = self.check(self.data300a)
        self.assertIn("Accepted rows: 1", body)
        _s, _h, body = self.check(
            csv_bytes(OFFICIAL_300_301_HEADER, [rowcase()], encoding="cp1256"),
            kind="cases",
            encoding="windows-1256",
        )
        self.assertIn("Accepted rows: 1", body)


if __name__ == "__main__":
    unittest.main()
