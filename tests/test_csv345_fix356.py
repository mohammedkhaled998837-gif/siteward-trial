"""Task 356: breaker-345 defects.

Each test fails on the pre-fix code: reports.csv manual quoting
(site name with quote+comma shifts columns, formula site name
exported raw), deleting a site whose only record is a plan item
(500 from the foreign key), and site-grain hours import accepting
1e400 (rates poisoned to 0.00).
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.importing import parse_hours
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Csv345Tests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 6, 15)))
        self.c.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Test Co356",
                "import_date_format": "DMY",
                "hours_grain": "site",
            },
        )

    def tearDown(self):
        os.unlink(self.db)

    def sql(self, query, params=()):
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def make_site(self, name):
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": name,
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        return self.sql("SELECT id FROM sites WHERE name=?", (name,))[0][0]

    def report_rows(self, site_id):
        status, _h, body = self.c.request(
            "GET", f"/reports.csv?site={site_id}&start=2028-01-01&end=2028-01-31"
        )
        self.assertTrue(status.startswith("200"), (status, body))
        return list(csv.reader(io.StringIO(body)))

    def test_reports_csv_quote_comma_and_formula_site_names(self):
        quoted = self.make_site('Yard356 "North", Annex')
        rows = self.report_rows(quoted)
        self.assertEqual(len(rows[0]), 35)
        self.assertEqual(
            rows[0][-5:],
            [
                "hours_allocation",
                "cross_month_periods",
                "unallocated_hours",
                "outside_period_hours",
                "hours_in_entries_overlapping_period",
            ],
        )
        self.assertEqual(len(rows[1]), 35, rows)
        self.assertEqual(rows[1][0], 'Yard356 "North", Annex')
        self.assertEqual(rows[1][1], "2028-01-01")
        self.assertEqual(rows[1][2], "2028-01-31")

        formula = self.make_site("=356+1")
        rows = self.report_rows(formula)
        self.assertEqual(len(rows[1]), 35, rows)
        # Neutralised like the owner CSV: leading apostrophe, so a
        # spreadsheet shows the name instead of running it.
        self.assertEqual(rows[1][0], "'=356+1")

        # A newline inside a site name is now refused from the
        # screen, but a legacy database can still hold one, and
        # reports.csv must quote it so the columns do not shift.
        status, _h, _body = self.c.post(
            "/sites",
            {
                "name": "Yard356\nSouth",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2028-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE name=?", ("Yard356\nSouth",)),
            [(0,)],
        )
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        legacy = dict(
            conn.execute("SELECT * FROM sites WHERE id=?", (formula,)).fetchone()
        )
        legacy.pop("id")
        legacy["name"] = "Yard356\nSouth"
        columns = ", ".join(legacy)
        marks = ", ".join("?" for _ in legacy)
        cursor = conn.execute(
            f"INSERT INTO sites ({columns}) VALUES ({marks})",
            tuple(legacy.values()),
        )
        newline = cursor.lastrowid
        conn.commit()
        conn.close()
        rows = self.report_rows(newline)
        self.assertEqual(len(rows), 2, rows)
        self.assertEqual(len(rows[1]), 35, rows)
        self.assertEqual(rows[1][0], "Yard356\nSouth")

    def test_delete_plan_only_site_refused_named_not_500(self):
        site_id = self.make_site("Plan356")
        status, _h, body = self.c.post(
            "/plan/items",
            {
                "site_id": str(site_id),
                "area": "Whole site",
                "title": "General site inspection356",
                "item_type": "general",
                "basis": "owner",
                "frequency_kind": "weekly",
                "weekday": "0",
                "interval_days": "",
                "anchor_date": "",
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": "Layla356",
                "competence_recorded": "yes",
                "active_from": "2028-02-01",
                "active_to": "2028-02-28",
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body))
        status, _h, body = self.c.post(f"/sites/{site_id}/delete", {})
        self.assertFalse(status.startswith("500"), (status, body))
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Plan356", body)
        self.assertIn("cannot be deleted", body)
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE id=?", (site_id,)), [(1,)]
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM plan_items WHERE site_id=?", (site_id,)),
            [(1,)],
        )
        # A site with nothing attached still deletes.
        empty = self.make_site("Empty356")
        status, _h, body = self.c.post(f"/sites/{empty}/delete", {})
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM sites WHERE id=?", (empty,)), [(0,)]
        )

    def test_site_grain_huge_hours_refused_named(self):
        text = (
            "site,period_start,period_end,hours_worked\n"
            "North356,2028-01-01,2028-01-31,1e400\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names={"North356"},
            employee_ids=set(),
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
        )
        self.assertEqual(rows, [])
        joined = "\n".join(errors)
        self.assertIn("Line 2", joined)
        self.assertIn("1e400", joined)
        # A large real site total still imports: 25,000 workers at
        # 80 hours in the month.
        text = (
            "site,period_start,period_end,hours_worked\n"
            "North356,2028-01-01,2028-01-31,2000000\n"
        )
        rows, errors, _d = parse_hours(
            text,
            site_names={"North356"},
            employee_ids=set(),
            existing_keys=set(),
            slash_format="DMY",
            grain="site",
        )
        self.assertEqual(errors, [])
        self.assertEqual(rows[0]["hours"], "2000000")

    def test_site_total_hours_edit_huge_refused_named(self):
        site_id = self.make_site("Edit356")
        conn = sqlite3.connect(self.db)
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,"
            "period_start,period_end,hours) VALUES('',?,"
            "'2028-01-01','2028-01-31','10000')",
            (site_id,),
        )
        conn.commit()
        entry_id = conn.execute("SELECT id FROM hours_entries").fetchone()[0]
        conn.close()
        status, _h, body = self.c.post(f"/hours/{entry_id}/edit", {"hours": "1e400"})
        self.assertFalse(status.startswith("303"), (status, body))
        self.assertIn("Nothing changed", body)
        self.assertEqual(self.sql("SELECT hours FROM hours_entries"), [("10000",)])
        # A large real correction still saves.
        status, _h, body = self.c.post(f"/hours/{entry_id}/edit", {"hours": "2000000"})
        self.assertTrue(status.startswith("303"), (status, body))
        self.assertEqual(self.sql("SELECT hours FROM hours_entries"), [("2000000",)])


if __name__ == "__main__":
    unittest.main()
