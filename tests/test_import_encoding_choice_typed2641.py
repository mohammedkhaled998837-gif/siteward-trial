"""Import encoding choice is read as typed.

The encoding select is a closed choice (UTF-8 or Windows-1256). An
unoffered typed value used to be refused without naming it, and a
whitespace control character around a real choice was refused without
naming the character. Only utf-8 or windows-1256 imports; anything
else is refused naming the encoding field and the typed value (or its
U+XXXX code), with 0 imported.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import ROSTER_HEADER, Client


class ImportEncodingChoiceTypedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR") or None)
        self.db = os.path.join(self.tmp.name, "t.db")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 1)))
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
                "name": "Riverside Tower",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.data = (
            ROSTER_HEADER
            + "E001,Omar Hassan,Carpenter,Riverside Tower,2024-01-08,employee\n"
        ).encode()

    def tearDown(self):
        self.tmp.cleanup()

    def workers(self):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(
            "SELECT employee_id, full_name FROM workers ORDER BY employee_id"
        ).fetchall()
        conn.close()
        return rows

    def upload(self, encoding, data=None):
        return self.c.post(
            "/import/roster",
            {"encoding": encoding},
            files={"file": ("roster.csv", self.data if data is None else data)},
        )

    def test_typed_encoding_refused_named_zero_imported(self):
        # Hand calc: six poisoned values, each refused naming the
        # encoding field and the typed value or code; workers stay [].
        for typed, named in (
            ("banana", "banana"),
            ("UTF-8", "UTF-8"),
            ("\x0butf-8", "U+000B"),
            ("windows-1256\x85", "U+0085"),
            ("utf-8\x0c", "U+000C"),
            ("<script>2641", "&lt;script&gt;2641"),
        ):
            status, _h, body = self.upload(typed)
            self.assertTrue(status.startswith("200"), (typed, status))
            self.assertIn("encoding", body.lower(), typed)
            self.assertIn(named, body, typed)
            self.assertIn("0 imported", body, typed)
            self.assertEqual(self.workers(), [], typed)
        # Empty stays the required-choice refusal, still 0 imported.
        status, _h, body = self.upload("")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("never guessed", body)
        self.assertEqual(self.workers(), [])
        # Clean utf-8 imports exactly one worker.
        status, _h, body = self.upload("utf-8")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("1 added", body)
        self.assertEqual(self.workers(), [("E001", "Omar Hassan")])

    def test_clean_windows1256_arabic_still_imports(self):
        text = (
            ROSTER_HEADER
            + "E002,أحمد الشريف,Carpenter,Riverside Tower,2024-01-08,employee\n"
        )
        status, _h, body = self.upload("windows-1256", text.encode("cp1256"))
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("1 added", body)
        self.assertEqual(self.workers(), [("E002", "أحمد الشريف")])


if __name__ == "__main__":
    unittest.main()
