"""The entry-hours total is named for what it sums.

Hand numbers, March 2026 report, allocation not chosen:
- 100h fully inside March (Mar 1-31): allocated 100.
- 100h Mar 15-Apr 15 (32 days): 17/32 inside = 53.125
  unallocated, 15/32 = 46.875 outside, allocated 0.
- Hours in entries overlapping the period = 100 + 100 = 200,
  and 100 allocated + 53.125 + 46.875 = 200. The fully-inside
  entry counts in full, so the total is not "overlapping hours"
  in the sense of double-counted time; the column and the owner
  figure say hours_in_entries_overlapping_period.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal

from siteward import store
from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class EntryHoursNameTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3)))
        store.connect(self.db).close()

    def tearDown(self):
        os.unlink(self.db)

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:500]))
        return body

    def test_entry_hours_total_named_for_what_it_sums(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            "INSERT INTO sites(name,street_address,city,state,zip,naics_code,"
            "industry_description,ein_number,size_code,establishment_type,"
            "opened_date,log_arrangement,shared_log_with) VALUES(?,?,?,?,?,"
            "?,?,?,?,?,?,?,?)",
            (
                "Alpha4826",
                "1 Yard Rd",
                "Springfield",
                "IL",
                "62701",
                "236220",
                "Construction",
                "123456789",
                "21",
                "1",
                "2026-01-01",
                "own_log",
                "",
            ),
        )
        site = cur.lastrowid
        for start, end in (("2026-03-01", "2026-03-31"), ("2026-03-15", "2026-04-15")):
            conn.execute(
                "INSERT INTO hours_entries(employee_id,site_id,period_start,"
                "period_end,hours) VALUES('',?,?,?,100)",
                (site, start, end),
            )
        conn.commit()
        conn.close()

        body = self.get(f"/reports.csv?site={site}&start=2026-03-01&end=2026-03-31")
        row = next(iter(csv.DictReader(io.StringIO(body))))
        self.assertNotIn("overlapping_entry_hours", row)
        self.assertEqual(
            Decimal(row["hours_in_entries_overlapping_period"]), Decimal(200)
        )
        self.assertEqual(Decimal(row["hours_worked"]), Decimal(100))
        self.assertEqual(Decimal(row["unallocated_hours"]), Decimal("53.125"))
        self.assertEqual(Decimal(row["outside_period_hours"]), Decimal("46.875"))

        owner = self.get("/reports/owner.csv?month=2026-03&site=all")
        flat = {r["figure"]: r["value"] for r in csv.DictReader(io.StringIO(owner))}
        self.assertNotIn("Combined overlapping_entry_hours", flat)
        self.assertEqual(
            Decimal(flat["Combined hours_in_entries_overlapping_period"]),
            Decimal(200),
        )

    def test_issued_payload_with_old_key_reads_same_total(self):
        app = SitewardApp(self.db, today_fn=lambda: date(2027, 5, 3))
        figures = {"hours": "100", "dart_cases": 0}
        payload = {
            "combined": figures,
            "trir_count": 0,
            "sites": [
                {
                    "name": "Alpha4826",
                    "figures": figures,
                    "trir_count": 0,
                    "unallocated_hours": "53.125",
                    "outside_hours": "46.875",
                    "overlapping_hours": "200",
                }
            ],
            "inspections": [],
            "actions": {
                "open_start": 0,
                "opened": 0,
                "closed": 0,
                "open_end": 0,
                "overdue": [],
            },
        }
        flat = app._owner_flat(payload)
        self.assertEqual(
            Decimal(flat["Combined hours_in_entries_overlapping_period"]),
            Decimal(200),
        )


if __name__ == "__main__":
    unittest.main()
