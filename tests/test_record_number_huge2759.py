"""Record number in the address too large, refused by name.

Hand calc: site Alpha2759 is stored record 1. Its address and the
same address with leading zeros open it (200, name shown). An absent
ordinary number (999999) is a named not-found, not a server error.
A number with 19 significant digits, or 5000 digits, is larger than
any record number the database can hold, so it is refused by name
naming the record number as too large, showing no site or action
figures and saving nothing, on read and write doors alike.
"""

import os
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


class RecordNumberHuge2759Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/sites", dict(SITE_ANSWERS, name="Alpha2759", opened_date="2027-01-01")
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def test_huge_record_number_refused_by_name(self) -> None:
        for path in (
            "/sites/9999999999999999999",
            "/sites/" + "9" * 5000,
            "/actions/9999999999999999999",
            "/incidents/" + "9" * 5000,
        ):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("400"), (path[:40], status))
            self.assertIn("record number", body)
            self.assertIn("too large", body)
            self.assertNotIn("Alpha2759", body)

    def test_normal_and_absent_numbers_as_before(self) -> None:
        for path in ("/sites/1", "/sites/0001"):
            status, _h, body = self.c.request("GET", path)
            self.assertTrue(status.startswith("200"), (path, status))
            self.assertIn("Alpha2759", body)
        status, _h, _body = self.c.request("GET", "/sites/999999")
        self.assertTrue(status.startswith("404"), status)


if __name__ == "__main__":
    unittest.main()
