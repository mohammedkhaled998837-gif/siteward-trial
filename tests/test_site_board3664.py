"""Site board: establishments per state at an entered date.

Hand calculation first (as-of 2027-02-10):
- =North3664 opened 2026-01-05, every identity field entered,
  own establishment, own log: operating, complete.
- South3664 opened 2026-06-01, EIN and size left unchosen,
  own establishment, own log: operating, gaps ein_number and
  size_code named.
- East3664 opened 2027-03-01 (after the as-of), short-term,
  shared log with =North3664: not yet opened, apart.
- West3664 opened 2025-01-01, closed 2027-01-15 from its site
  screen: closed, reason named.
Board: sites 4, operating 2, closed 1, not yet opened 1,
operating complete 1 of 2 = 50.00%, own-establishment
operating 2, own-log operating 2, shared-log operating 0,
oldest operating =North3664 (2026-01-05), next opening
East3664 (2027-03-01), latest closure West3664 (2027-01-15).
Filling South3664's EIN and size on its site screen moves the
board: complete 2, share 100.00%.
CSV: header + 4 rows, as-of in every row, formula site escaped.
No as-of: recorded counts only, share undefined, CSV refused
naming asof. Bad as-of named, no counts.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

BASE = {
    "street_address": "9 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}


class SiteBoard3664Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Board3664 Co",
                "import_date_format": "DMY",
                "hours_grain": "worker",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Dina3664",
                "safety_manager_since": "2027-01-04",
            },
        )
        self.post_ok(
            "/sites",
            dict(BASE, name="=North3664", opened_date="2026-01-05"),
        )
        self.post_ok(
            "/sites",
            dict(
                BASE,
                name="South3664",
                opened_date="2026-06-01",
                ein_number="",
                size_code="",
            ),
        )
        self.post_ok(
            "/sites",
            dict(
                BASE,
                name="East3664",
                opened_date="2027-03-01",
                expected_duration="short_term",
                log_arrangement="shared_log",
                shared_log_with="=North3664",
                is_establishment="0",
            ),
        )
        self.post_ok(
            "/sites",
            dict(BASE, name="West3664", opened_date="2025-01-01"),
        )
        west_id = self.sql("SELECT id FROM sites WHERE name='West3664'")[0][0]
        self.post_ok(
            f"/sites/{west_id}/close",
            {"closed_date": "2027-01-15", "closure_reason": "done3664"},
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM sites"), [(4,)])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str] | None = None) -> str:
        status, _h, body = self.c.post(path, fields or {})
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_hand_calc_csv_and_screen_move(self) -> None:
        body = self.get_ok("/site-board?asof=2027-02-10")
        for needle in (
            "Site board",
            "sites: 4",
            "operating: 2",
            "closed: 1",
            "not yet opened: 1",
            "complete identity: 1",
            "complete share: 50.00%",
            "own establishment operating: 2",
            "own log operating: 2",
            "shared log operating: 0",
            "=North3664",
            "2026-01-05",
            "South3664",
            "ein_number",
            "size_code",
            "East3664",
            "2027-03-01",
            "West3664",
            "2027-01-15",
            "done3664",
            "/site-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)

        status, _h, raw = self.c.request("GET", "/site-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(raw)))
        self.assertEqual(len(rows), 5, rows)
        self.assertTrue(all(r[0] == "2027-02-10" for r in rows[1:]), rows)
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=North3664", by_site)
        self.assertEqual(by_site["'=North3664"][2], "operating", rows)
        self.assertEqual(by_site["South3664"][2], "operating", rows)
        self.assertIn("ein_number", by_site["South3664"][3])
        self.assertIn("size_code", by_site["South3664"][3])
        self.assertEqual(by_site["East3664"][2], "not yet opened", rows)
        self.assertEqual(by_site["West3664"][2], "closed", rows)

        # Filling the gaps on the site screen moves the board.
        south_id = self.sql("SELECT id FROM sites WHERE name='South3664'")[0][0]
        self.post_ok(
            f"/sites/{south_id}",
            dict(BASE, name="South3664", opened_date="2026-06-01"),
        )
        body = self.get_ok("/site-board?asof=2027-02-10")
        self.assertIn("complete identity: 2", body)
        self.assertIn("complete share: 100.00%", body)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/site-board")
        self.assertIn("sites: 4", body)
        self.assertIn("complete share: undefined", body)
        self.assertIn("no date is assumed", body)
        _s, _h, raw = self.c.request("GET", "/site-board.csv")
        self.assertIn("asof is empty", raw)
        body = self.get_ok("/site-board?asof=2027-02-29")
        self.assertIn("not a valid YYYY-MM-DD date", body)
        self.assertNotIn("operating:", body)


if __name__ == "__main__":
    unittest.main()
