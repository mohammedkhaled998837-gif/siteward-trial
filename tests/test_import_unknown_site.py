"""Importing rows for a site that is not recorded is refused by name.

The import screens validate the site before these functions run, but
the storage layer must not crash with a bare TypeError (or import
anything) if it is handed a row naming an unknown site.
"""

import os
import tempfile
import unittest

from siteward import store


class UnknownSiteImportTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.conn = store.connect(self.db)

    def tearDown(self):
        self.conn.close()
        os.unlink(self.db)

    def test_roster_row_for_unknown_site_refused_by_name(self):
        rows = [
            {
                "employee_id": "E1007",
                "full_name": "Test Worker",
                "job_title": "Carpenter",
                "site": "Nowhere Yard",
                "hire_date": "2026-01-05",
                "employment_type": "employee",
                "date_of_birth": "",
                "sex": "",
                "address": "",
                "day_to_day_supervised": "",
                "company": "",
            }
        ]
        with self.assertRaises(ValueError) as caught:
            store.import_roster_rows(self.conn, rows)
        self.assertIn("Nowhere Yard", str(caught.exception))
        self.assertIn("nothing was imported", str(caught.exception))
        count = self.conn.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
        self.assertEqual(count, 0)

    def test_hours_row_for_unknown_site_refused_by_name(self):
        rows = [
            {
                "employee_id": "E1007",
                "site": "Nowhere Yard",
                "period_start": "2026-01-05",
                "period_end": "2026-01-11",
                "hours": "40",
            }
        ]
        with self.assertRaises(ValueError) as caught:
            store.import_hours_rows(self.conn, rows)
        self.assertIn("Nowhere Yard", str(caught.exception))
        self.assertIn("nothing was imported", str(caught.exception))
        count = self.conn.execute("SELECT COUNT(*) FROM hours_entries").fetchone()[0]
        self.assertEqual(count, 0)

    def test_mixed_roster_batch_imports_nothing(self):
        # A valid row before the unknown-site row must not slip in:
        # the refusal says nothing was imported, so nothing may be.
        self.conn.execute("INSERT INTO sites(name) VALUES('Quay Yard')")
        self.conn.commit()
        base = {
            "full_name": "Test Worker",
            "job_title": "Carpenter",
            "hire_date": "2026-01-05",
            "employment_type": "employee",
            "date_of_birth": "",
            "sex": "",
            "address": "",
            "day_to_day_supervised": "",
            "company": "",
        }
        rows = [
            dict(base, employee_id="E1007A", site="Quay Yard"),
            dict(base, employee_id="E1007B", site="Nowhere Yard"),
        ]
        with self.assertRaises(ValueError):
            store.import_roster_rows(self.conn, rows)
        count = self.conn.execute("SELECT COUNT(*) FROM workers").fetchone()[0]
        self.assertEqual(count, 0)

    def test_mixed_hours_batch_imports_nothing(self):
        self.conn.execute("INSERT INTO sites(name) VALUES('Quay Yard')")
        self.conn.commit()
        rows = [
            {
                "employee_id": "E1007A",
                "site": "Quay Yard",
                "period_start": "2026-01-05",
                "period_end": "2026-01-11",
                "hours": "40",
            },
            {
                "employee_id": "E1007A",
                "site": "Nowhere Yard",
                "period_start": "2026-01-12",
                "period_end": "2026-01-18",
                "hours": "40",
            },
        ]
        with self.assertRaises(ValueError):
            store.import_hours_rows(self.conn, rows)
        count = self.conn.execute("SELECT COUNT(*) FROM hours_entries").fetchone()[0]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
