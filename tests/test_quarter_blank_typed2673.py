"""Blank year/quarter in the quarter address is refused by name.

A present-but-blank typed value must not be silently replaced by
the current year/quarter: the manager would read figures for a
quarter they never chose. Absent values still open the current
quarter, and a named year/quarter shows as before.
"""

import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class QuarterBlankTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Today fixed in Q2 2027: the substituted quarter would be
        # Q2 2027, the named one below Q1 2027.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_blank_year_or_quarter_refused_by_name(self) -> None:
        _s, _h, body = self.c.request("GET", "/reports/quarter?year=&quarter=1")
        self.assertIn("year &#x27;&#x27;", body)
        self.assertNotIn("Quarterly report — Q1 2027", body)

        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2027&quarter=")
        self.assertIn("quarter &#x27;&#x27;", body)
        self.assertNotIn("Quarterly report — Q2 2027", body)

        _s, _h, body = self.c.request("GET", "/reports/quarter?year=&quarter=")
        self.assertIn("year &#x27;&#x27;", body)
        self.assertIn("quarter &#x27;&#x27;", body)
        self.assertNotIn("Quarterly report — Q2 2027", body)

    def test_absent_and_named_still_show(self) -> None:
        _s, _h, body = self.c.request("GET", "/reports/quarter")
        self.assertIn("Quarterly report — Q2 2027", body)

        _s, _h, body = self.c.request("GET", "/reports/quarter?year=2027&quarter=1")
        self.assertIn("Quarterly report — Q1 2027", body)


if __name__ == "__main__":
    unittest.main()
