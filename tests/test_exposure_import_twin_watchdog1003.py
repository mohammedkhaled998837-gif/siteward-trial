"""Identical exposure sample twice in one lab file imports nothing.

Hand calculation first (today 2027-01-11, site opened 2026-12-01):
- Line 2 EX-1003A silica measured 62 against entered limit 50
  = 124.00% of limit, over.
- Line 3 EX-1003B identical in every other field, measured written
  62.0 (equal by value): the whole file is refused naming line 3
  and EX-1003A, 0 imported, live 0, over 0.
- Control: EX-1003A plus EX-1003C measured 40 = 80.00%, under:
  2 imported, live 2, over 1, under 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

HEADER = (
    "sample_id;site;agent;task_area;sampled_date;sampled_by;"
    "worker_or_area;measured_value;unit;limit_value;limit_basis;"
    "averaging_period;notes"
)
ROW_A = (
    "EX-1003A;Week Site1003;Respirable crystalline silica;Cutting bay;"
    "2027-01-06;Lab1003;Saw operator;62;ug/m3;50;"
    "29 CFR 1926.1153(d)(1) PEL, entered by manager;8-hour TWA;"
)
ROW_B_TWIN = (
    "EX-1003B;Week Site1003;Respirable crystalline silica;Cutting bay;"
    "2027-01-06;Lab1003;Saw operator;62.0;ug/m3;50;"
    "29 CFR 1926.1153(d)(1) PEL, entered by manager;8-hour TWA;"
)
ROW_C = (
    "EX-1003C;Week Site1003;Respirable crystalline silica;Cutting bay;"
    "2027-01-06;Lab1003;Saw operator;40;ug/m3;50;"
    "29 CFR 1926.1153(d)(1) PEL, entered by manager;8-hour TWA;"
)


class ExposureImportTwinWatchdog1003Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        status, _h, body = self.c.post(
            "/sites",
            {
                "name": "Week Site1003",
                "street_address": "9 Dock Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def import_file(self, text: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/exposure/import",
            {"encoding": "utf-8"},
            files={"file": ("lab.csv", text.encode("utf-8"))},
        )
        return status, str(body)

    def test_identical_twin_in_one_file_imports_nothing(self) -> None:
        status, body = self.import_file(
            HEADER + "\n" + ROW_A + "\n" + ROW_B_TWIN + "\n"
        )
        self.assertTrue(status.startswith("400"), (status, body[-400:]))
        self.assertIn("0 imported", body)
        self.assertIn("Line 3", body)
        self.assertIn("EX-1003A", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM exposure_samples"), [(0,)])

        status, body = self.import_file(HEADER + "\n" + ROW_A + "\n" + ROW_C + "\n")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2 imported", body)
        status, _h, page = self.c.request("GET", "/exposure")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("Live samples: 2", page)
        self.assertIn("over limit: 1", page)
        self.assertIn("under limit: 1", page)
        self.assertIn("124.00% of limit", page)
        self.assertIn("80.00% of limit", page)


if __name__ == "__main__":
    unittest.main()
