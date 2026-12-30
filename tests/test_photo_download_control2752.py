"""A control character in the typed photo download flag is refused
naming the field and its character code, serving no photo; the
invisible character alone in the message names nothing. Absent or
empty stays inline and download=1 downloads, as before.
"""

import base64
import os
import sqlite3
import tempfile
import unittest
from urllib.parse import quote

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


class PhotoDownloadControlTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.c.post(
            "/sites",
            {
                "name": "Photo Yard",
                "street_address": "1 Way",
                "city": "Akron",
                "state": "OH",
                "zip": "44301",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        status, _h, _b = self.c.post(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2026-02-01",
                "inspector": "Sara",
                "area": "Steel",
                "status": "done",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.c.post(
            "/inspections/1",
            {
                "form": "observation",
                "description": "Rail missing",
                "location": "Bay 9",
                "severity": "high",
                "observer": "Sara",
                "observed_date": "2026-02-01",
            },
            files={"photo": ("rail.png", PNG)},
        )
        self.assertTrue(status.startswith("303"), status)
        conn = sqlite3.connect(self.db)
        self.pid = conn.execute("SELECT MAX(id) FROM photos").fetchone()[0]
        conn.close()
        self.assertIsNotNone(self.pid)

    def tearDown(self):
        os.unlink(self.db)

    def test_control_download_refused_naming_code(self):
        for value, code in (
            ("\x0b1", "U+000B"),
            ("1\x85", "U+0085"),
            ("\x1b", "U+001B"),
        ):
            status, headers, body = self.c.request(
                "GET", f"/photos/{self.pid}?download={quote(value)}"
            )
            self.assertTrue(status.startswith("400"), (code, status))
            self.assertIn("download", body)
            self.assertIn(code, body)
            self.assertNotIn("PNG", body)
            self.assertNotIn("attachment", headers.get("Content-Disposition", ""))

    def test_absent_empty_and_one_as_before(self):
        for suffix, disposition in (
            ("", "inline"),
            ("?download=", "inline"),
            ("?download=1", "attachment"),
        ):
            status, headers, _b = self.c.request("GET", f"/photos/{self.pid}{suffix}")
            self.assertTrue(status.startswith("200"), (suffix, status))
            self.assertTrue(
                headers.get("Content-Disposition", "").startswith(disposition),
                (suffix, headers),
            )


if __name__ == "__main__":
    unittest.main()
