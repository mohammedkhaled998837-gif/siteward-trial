"""Annual report year presence is read as typed, never substituted.

Hand calc: harness today is 2027-01-15, so the absent year shows
2027 and a named 2026 shows 2026. A present-but-blank year must
not silently become 2027, and a whitespace control character
around 2026 must not silently become the clean year: both are
refused by name with no annual figures shown. Arabic-Indic and
space/tab padded spellings of 2026 read as before.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AnnualBlankTypedTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 15)))

    def tearDown(self):
        os.unlink(self.db)

    def test_blank_year_refused_by_name_no_figures(self):
        _s, _h, body = self.c.request("GET", "/reports/annual?year=")
        self.assertIn("year &#x27;&#x27; is blank", body)
        self.assertNotIn("Annual report — 2027", body)
        self.assertNotIn("All sites combined", body)

    def test_control_padded_year_refused_by_code_no_figures(self):
        for encoded, code in (("%0B2026", "U+000B"), ("2026%C2%85", "U+0085")):
            _s, _h, body = self.c.request("GET", f"/reports/annual?year={encoded}")
            self.assertIn(code, body, encoded)
            self.assertNotIn("Annual report — 2026", body, encoded)
            self.assertNotIn("All sites combined", body, encoded)

    def test_absent_and_named_year_read_as_before(self):
        _s, _h, body = self.c.request("GET", "/reports/annual")
        self.assertIn("Annual report — 2027", body)
        for encoded in ("2026", "٢٠٢٦", "%202026%20", "%092026%09"):
            _s, _h, body = self.c.request("GET", f"/reports/annual?year={encoded}")
            self.assertIn("Annual report — 2026", body, encoded)
