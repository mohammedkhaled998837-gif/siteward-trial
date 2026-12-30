"""An uploaded file name refuses control characters by name.

The name is stored with the batch, photo or evidence record and
printed wherever that record is shown; the 300-character cap guards
size, not character class, so NUL/escape bytes must not freeze into
history that is never edited.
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


class UploadFilenameControlCharTests(unittest.TestCase):
    def setUp(self) -> None:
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(
        self, query: str, params: tuple[object, ...] = ()
    ) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def counts(self) -> tuple[object, object, object]:
        return (
            self.sql("SELECT COUNT(*) FROM workers")[0][0],
            self.sql("SELECT COUNT(*) FROM applied_files")[0][0],
            self.sql("SELECT COUNT(*) FROM pending_imports")[0][0],
        )

    def upload(self, filename: str) -> tuple[str, object, str]:
        return self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": (filename, ROSTER)},
        )

    def test_control_chars_refused_nothing_stored(self) -> None:
        for filename, code in (
            ("roster\x00.csv", "U+0000"),
            ("roster.csv\x0b", "U+000B"),
            ("ros\x1bter.csv", "U+001B"),
        ):
            status, _h, body = self.upload(filename)
            self.assertTrue(status.startswith("400"), (status, body))
            self.assertIn("file", body)
            self.assertIn(code, body)
            self.assertEqual(self.counts(), (0, 0, 0))

    def test_clean_arabic_name_with_tab_records_whole(self) -> None:
        name = "قائمة\tالعمال.csv"
        status, _h, body = self.upload(name)
        self.assertTrue(status.startswith("200"), (status, body))
        self.assertIn("1 added", body)
        self.assertEqual(self.counts(), (1, 1, 0))
        self.assertEqual(self.sql("SELECT filename FROM applied_files"), [(name,)])


if __name__ == "__main__":
    unittest.main()
