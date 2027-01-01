"""Partial-period notice prints each period once, readable at 2dp.

Hand numbers (allocation not chosen):
- 40 entries of 160h, 2026-12-01..2026-12-31 (31d), report period
  2026-12-01..2026-12-30 (30d inside): per entry unallocated
  30/31 x 160 = 154.8387..., outside 1/31 x 160 = 5.1613....
  Together: 6400 hours = 0 allocated + 6193.55 unallocated
  (192000/31 = 6193.548...) + 206.45 outside (6400/31 = 206.4516...).
  Printed once, not 40 times; CSV shows the same rounded sums.
- 100h 2026-03-15..04-15 in March: 17/32 inside = 53.125
  unallocated, 15/32 = 46.875 outside; printed parts at 2dp must
  still sum to the printed total: 53.12 + 46.88 = 100.
- A second, different period gets its own line: 310h
  2027-01-01..01-31 seen 2027-01-10..01-20: 11/31 inside = 110
  unallocated, 200 outside, printed 110 / 200.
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


class PartialNoticeTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2026, 12, 30)))
        store.connect(self.db).close()
        conn = self.conn()
        for key, value in (
            ("company_name", "Notice Co"),
            ("trir_numerator", "HIJ"),
            ("safety_manager_name", "Manager One"),
        ):
            conn.execute(
                "INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, value)
            )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.db)

    def conn(self):
        conn = sqlite3.connect(self.db)
        conn.row_factory = sqlite3.Row
        return conn

    def site(self, name):
        fields = {
            "street_address": "1 Yard Rd",
            "city": "Springfield",
            "state": "IL",
            "zip": "62701",
            "naics_code": "236220",
            "industry_description": "Construction",
            "ein_number": "123456789",
            "size_code": "21",
            "establishment_type": "1",
            "opened_date": "2026-01-01",
            "log_arrangement": "own_log",
            "shared_log_with": "",
        }
        conn = self.conn()
        cols = ",".join(fields)
        cur = conn.execute(
            f"INSERT INTO sites(name,{cols}) VALUES(?,{','.join('?' * len(fields))})",
            (name, *fields.values()),
        )
        conn.commit()
        conn.close()
        return cur.lastrowid

    def hours(self, site_id, start, end, amount, employee=""):
        conn = self.conn()
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES(?,?,?,?,?)",
            (employee, site_id, start, end, str(amount)),
        )
        conn.commit()
        conn.close()

    def get(self, path):
        status, _headers, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[:500]))
        return body

    def test_partial_month_rates_use_full_hours_on_screen_and_csv(self):
        site = self.site("Alpha")
        self.hours(site, "2026-12-01", "2026-12-31", "100")
        conn = self.conn()
        store.set_setting(conn, "hours_allocation", "by_day")
        conn.execute(
            "INSERT INTO incidents(case_number,employee_name,site_id,"
            "incident_date,description,recordable,outcome) "
            "VALUES('2026-01','Worker',?,'2026-12-01','Cut',1,'J')",
            (site,),
        )
        conn.commit()
        conn.close()
        query = f"?site={site}&start=2026-12-01&end=2026-12-03"
        page = self.get("/reports" + query)
        # 200000 / (300 / 31) = 20666.67, while 200000 / 9.68 = 20661.16.
        self.assertIn("9.68</td>", page)
        self.assertIn("20666.67", page)
        self.assertNotIn("9.677", page)
        row = next(csv.DictReader(io.StringIO(self.get("/reports.csv" + query))))
        self.assertEqual(row["hours_worked"], "9.68")
        self.assertIn("20666.67", row.values())
        self.assertEqual(row["outside_period_hours"], "90.32")
        self.assertEqual(row["hours_in_entries_overlapping_period"], "100")

    def test_forty_identical_entries_print_once_at_2dp_sums_unchanged(self):
        site = self.site("Alpha")
        for n in range(40):
            self.hours(site, "2026-12-01", "2026-12-31", "160", employee=f"E{n:03d}")
        body = self.get(f"/reports?site={site}&start=2026-12-01&end=2026-12-30")
        # The notice line once (a separate zero-allocated-hours
        # warning also names the period once, without figures).
        self.assertEqual(body.count("6400 hours"), 1)
        self.assertNotIn("160 hours = 0 allocated here", body)
        self.assertIn(
            "2026-12-01 to 2026-12-31, 40 entries (6400 hours = "
            "0 allocated here + 6193.55 unallocated + "
            "206.45 outside this period)",
            body,
        )
        self.assertNotIn("154.8387096774193548387096774", body)
        self.assertNotIn("5.1612903225806451612903226", body)
        csv_body = self.get(f"/reports.csv?site={site}&start=2026-12-01&end=2026-12-30")
        row = next(iter(csv.DictReader(io.StringIO(csv_body))))
        self.assertEqual(Decimal(row["hours_worked"]), Decimal(0))
        # Verify the original six-place totals before formatting the export.
        conn = self.conn()
        exact = store.hours_breakdown(conn, "2026-12-01", "2026-12-30", site)
        conn.close()
        self.assertEqual(
            exact["unallocated"].quantize(Decimal("0.000001")), Decimal("6193.548387")
        )
        self.assertEqual(
            exact["outside"].quantize(Decimal("0.000001")), Decimal("206.451613")
        )
        # The readable export shows the same rounded parts as the notice.
        self.assertEqual(row["unallocated_hours"], "6193.55")
        self.assertEqual(row["outside_period_hours"], "206.45")
        self.assertEqual(
            Decimal(row["hours_in_entries_overlapping_period"]), Decimal(6400)
        )

    def test_printed_parts_sum_to_printed_total_and_periods_stay_separate(self):
        site = self.site("Alpha")
        self.hours(site, "2026-03-15", "2026-04-15", "100")
        body = self.get(f"/reports?site={site}&start=2026-03-01&end=2026-03-31")
        self.assertIn(
            "2026-03-15 to 2026-04-15 (100 hours = 0 allocated "
            "here + 53.12 unallocated + 46.88 outside this period)",
            body,
        )
        self.hours(site, "2027-01-01", "2027-01-31", "310")
        body = self.get(f"/reports?site={site}&start=2027-01-10&end=2027-01-20")
        self.assertIn(
            "2027-01-01 to 2027-01-31 (310 hours = 0 allocated "
            "here + 110 unallocated + 200 outside this period)",
            body,
        )


if __name__ == "__main__":
    unittest.main()
