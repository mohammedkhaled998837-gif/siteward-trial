"""Printed totals must equal the printed lines, exactly (sheet4226).

Hand calculation first:
- Chemical board, one place/unit: 123456789012345678901234567890.01 L
  + 0.02 L = 123456789012345678901234567890.03 L. The quantity has
  no length bound on the screen, so the total must not round the
  typed lines away under the default Decimal context.
- Hours board: Alpha4226 123456789012345678901234567890.01 hours and
  Beta4226 0.02 hours (legacy rows the board reads) print site
  totals exactly and a header total of
  123456789012345678901234567890.03; shares 100.00% and 0.00%.
- Normal numbers keep their text: 12.5 + 2.5 = 15 L.
Screen and CSV must agree.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BIG = "123456789012345678901234567890.01"
TOTAL = "123456789012345678901234567890.03"


class PrintedTotalsExact4226Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.get_ok("/sites")  # first request creates the schema
        self.sql("INSERT INTO sites (id, name) VALUES (1, 'Alpha4226')")
        self.sql("INSERT INTO sites (id, name) VALUES (2, 'Beta4226')")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple = ()) -> list:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.commit()
        conn.close()
        return rows

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_chemical_total_equals_printed_lines(self) -> None:
        for product, qty in (("Big4226", BIG), ("Small4226", "0.02")):
            self.sql(
                "INSERT INTO chemicals (site_id, product_identifier,"
                " work_area, quantity, unit) VALUES (1, ?, 'Store4226',"
                " ?, 'L')",
                (product, qty),
            )
        body = self.get_ok("/chemical-board")
        self.assertIn(f"{BIG} L", body)
        self.assertIn("0.02 L", body)
        self.assertIn(f"Quantity totals: {TOTAL} L", body)
        rows = list(csv.DictReader(io.StringIO(self.get_ok("/chemical-board.csv"))))
        self.assertEqual([r["quantity_total"] for r in rows], [TOTAL], rows)

    def test_chemical_normal_total_text_unchanged(self) -> None:
        for product, qty in (("A4226", "12.5"), ("B4226", "2.5")):
            self.sql(
                "INSERT INTO chemicals (site_id, product_identifier,"
                " work_area, quantity, unit) VALUES (1, ?, 'Store4226',"
                " ?, 'L')",
                (product, qty),
            )
        body = self.get_ok("/chemical-board")
        self.assertIn("Quantity totals: 15 L", body)

    def test_hours_totals_equal_printed_lines(self) -> None:
        self.sql(
            "INSERT INTO hours_entries (employee_id, site_id,"
            " period_start, period_end, hours) VALUES"
            " ('W4226a', 1, '2027-02-01', '2027-02-05', ?)",
            (BIG,),
        )
        self.sql(
            "INSERT INTO hours_entries (employee_id, site_id,"
            " period_start, period_end, hours) VALUES"
            " ('W4226b', 2, '2027-02-01', '2027-02-05', '0.02')",
        )
        body = self.get_ok("/hours-board?asof=2027-02-10")
        self.assertIn(f"total hours: {TOTAL}", body)
        self.assertIn(f"{BIG} hours", body)
        self.assertIn("0.02 hours", body)
        self.assertIn("100.00%", body)
        self.assertIn("0.00%", body)
        rows = list(
            csv.DictReader(io.StringIO(self.get_ok("/hours-board.csv?asof=2027-02-10")))
        )
        by_site = {r["site"]: r for r in rows}
        self.assertEqual(by_site["Alpha4226"]["total_hours"], BIG, rows)
        self.assertEqual(by_site["Beta4226"]["total_hours"], "0.02", rows)
        self.assertEqual(by_site["Alpha4226"]["share_of_counted_hours"], "100.00%")
        self.assertEqual(by_site["Beta4226"]["share_of_counted_hours"], "0.00%")
