"""Company kind choice read as typed, refused by name.

Hand calc: kind VT+own, subcontractor+FF and NEL+own are each
refused naming Company kind and the U+ code, companies stay 0;
kind banana and OWN are refused naming the typed value, companies
stay 0; empty kind stays required, companies 0. A clean
subcontractor records (companies 1, kind subcontractor). Editing
it to banana or VT+own is refused named and kind stays
subcontractor; editing to space/tab-padded own saves, kind own.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class CompanyKindTypedTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def kinds(self) -> list[str]:
        conn = sqlite3.connect(self.db)
        found = conn.execute("SELECT kind FROM companies ORDER BY id").fetchall()
        conn.close()
        return [str(row[0]) for row in found]

    def create(self, kind: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/companies",
            {"name": "Steel2617", "kind": kind, "contact": "", "scope": ""},
        )
        return status, body

    def test_poisoned_kind_refused_named_nothing_saved(self) -> None:
        for kind, named in (
            ("\x0bown", "U+000B"),
            ("subcontractor\x0c", "U+000C"),
            ("\x85own", "U+0085"),
            ("banana", "banana"),
            ("OWN", "OWN"),
            ("<script>2617", "&lt;script&gt;2617"),
        ):
            status, body = self.create(kind)
            self.assertTrue(status.startswith("200"), (kind, status))
            self.assertIn("Company kind", body)
            self.assertIn(named, body)
            self.assertEqual(self.kinds(), [])
        status, body = self.create("")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("never guessed", body)
        self.assertEqual(self.kinds(), [])

    def test_clean_records_and_edit_guard_holds(self) -> None:
        status, _body = self.create("subcontractor")
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.kinds(), ["subcontractor"])
        for kind, named in (("banana", "banana"), ("\x0bown", "U+000B")):
            status, _h, body = self.c.post(
                "/companies/1/edit",
                {"name": "Steel2617", "kind": kind, "contact": "", "scope": ""},
            )
            self.assertTrue(status.startswith("200"), (kind, status))
            self.assertIn("Company kind", body)
            self.assertIn(named, body)
            self.assertEqual(self.kinds(), ["subcontractor"])
        status, _h, _body = self.c.post(
            "/companies/1/edit",
            {"name": "Steel2617", "kind": " own\t", "contact": "", "scope": ""},
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.kinds(), ["own"])


if __name__ == "__main__":
    unittest.main()
