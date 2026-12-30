"""Task 214: breaker196 company defects.

Huge company name/contact must be refused by name with nothing saved;
ghost company edit/end/reopen/assign must be a named 404, not a silent
303. Normal company create/edit/end still work.
"""

import os
import sqlite3
import tempfile
import unittest

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Company196Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db))

    def tearDown(self):
        os.unlink(self.db)

    def count(self):
        conn = sqlite3.connect(self.db)
        n = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
        conn.close()
        return n

    def test_huge_name_and_contact_refused_nothing_saved(self):
        status, _h, body = self.c.post(
            "/companies",
            {
                "name": "N" * 100000,
                "kind": "subcontractor",
                "contact": "C" * 100000,
                "scope": "steel",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Company name is too long", body)
        self.assertIn("Contact is too long", body)
        self.assertIn("Nothing was saved", body)
        self.assertEqual(self.count(), 0)

    def test_huge_edit_refused_record_unchanged(self):
        self.c.post(
            "/companies",
            {
                "name": "SteelFix214",
                "kind": "subcontractor",
                "contact": "Sam",
                "scope": "steel",
            },
        )
        status, _h, body = self.c.post(
            "/companies/1/edit",
            {
                "name": "N" * 100000,
                "kind": "subcontractor",
                "contact": "C" * 100000,
                "scope": "steel",
            },
        )
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("too long", body)
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT name,contact FROM companies").fetchone()
        conn.close()
        self.assertEqual(row, ("SteelFix214", "Sam"))

    def test_ghost_company_named_404(self):
        for verb, data in (
            ("edit", {"name": "Ghost", "kind": "own"}),
            ("end", {"ended_date": "2027-03-01", "reason": "done"}),
            ("reopen", {"reason": "back"}),
            ("assign", {"employee_id": "W1"}),
        ):
            status, _h, body = self.c.post(f"/companies/99999/{verb}", data)
            self.assertTrue(status.startswith("404"), (verb, status))
            self.assertIn("99999", body)
            self.assertIn("not found", body.lower())
        self.assertEqual(self.count(), 0)

    def test_normal_company_still_works(self):
        status, _h, _b = self.c.post(
            "/companies",
            {
                "name": "SteelFix214",
                "kind": "subcontractor",
                "contact": "Sam 0100",
                "scope": "steel fixing",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        status, _h, _b = self.c.post(
            "/companies/1/end", {"ended_date": "2027-03-01", "reason": "scope complete"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.count(), 1)


if __name__ == "__main__":
    unittest.main()
