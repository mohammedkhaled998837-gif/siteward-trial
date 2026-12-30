"""An uploaded file name is capped like every other name.

Submissions are capped at 20 MB and typed names at 300 characters,
but the multipart file name was stored whole at any length into the
import batch and printed on the Import page forever.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import ROSTER_HEADER, Client

ROSTER = (
    ROSTER_HEADER + "E001,Omar Hassan,Carpenter,Yard,2028-01-08,employee\n"
).encode()


class UploadFilenameLimitTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Yard",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def counts(self):
        return (
            self.sql("SELECT COUNT(*) FROM workers")[0][0],
            self.sql("SELECT COUNT(*) FROM applied_files")[0][0],
            self.sql("SELECT COUNT(*) FROM pending_imports")[0][0],
        )

    def upload(self, filename):
        return self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": (filename, ROSTER)},
        )

    def test_over_limit_filename_refused_nothing_stored(self):
        status, _h, body = self.upload("x" * 297 + ".csv")
        self.assertTrue(status.startswith("400"), (status, body))
        self.assertIn("file", body)
        self.assertIn("301", body)
        self.assertIn("300", body)
        self.assertEqual(self.counts(), (0, 0, 0))

    def test_at_limit_filename_records_whole(self):
        status, _h, body = self.upload("y" * 296 + ".csv")
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("1 added", body)
        self.assertEqual(self.counts(), (1, 1, 0))
        lengths = self.sql("SELECT LENGTH(filename) FROM applied_files")
        self.assertEqual(lengths, [(300,)])
