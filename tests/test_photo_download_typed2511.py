"""A typed photo download flag is read as typed: only download=1
downloads; download=0/no/banana is refused by name serving no
photo bytes, never silently attachment. Absent/empty stays inline.
"""

import base64
import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


class PhotoDownloadTypedTests(unittest.TestCase):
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

    def test_typed_download_flag(self):
        status, headers, _b = self.c.request("GET", f"/photos/{self.pid}")
        self.assertTrue(status.startswith("200"), status)
        self.assertTrue(headers.get("Content-Disposition", "").startswith("inline"))
        status, headers, _b = self.c.request("GET", f"/photos/{self.pid}?download=1")
        self.assertTrue(status.startswith("200"), status)
        self.assertTrue(headers.get("Content-Disposition", "").startswith("attachment"))
        status, headers, _b = self.c.request("GET", f"/photos/{self.pid}?download=")
        self.assertTrue(status.startswith("200"), status)
        self.assertTrue(headers.get("Content-Disposition", "").startswith("inline"))

    def test_other_typed_values_refused_by_name(self):
        for value in ("0", "no", "banana"):
            status, headers, body = self.c.request(
                "GET", f"/photos/{self.pid}?download={value}"
            )
            self.assertTrue(status.startswith("400"), (value, status))
            self.assertIn(value, body)
            self.assertNotIn("attachment", headers.get("Content-Disposition", ""))
            self.assertNotIn("PNG", body)


if __name__ == "__main__":
    unittest.main()
