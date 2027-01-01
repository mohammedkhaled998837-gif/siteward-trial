"""Year board: 300A summaries per site at an entered year.

Hand calculation first (29 CFR 1904.32 annual summary
certification; no deadline or figure assumed), year 2026:
- Site A3651: summary certified by <Boss3651> on 2027-01-15.
- Site B3651: figures entered, not certified (draft).
- Site C3651: no 2026 summary; a certified 2025 summary counts
  apart as another year, never as 2026.
- Site =D3651: summary certified on 2027-01-20.
Totals: sites 4, summaries present 3, certified 2, draft 1,
missing 1, certified share 2/4 = 50.00%, other-year summaries 1.
CSV header + 4 rows, year in every row, formula site escaped,
certifier markup escaped on screen.
Certifying B3651 on the 300A screen moves the board: certified
3, draft 0, missing 1, share 75.00%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client


class YearBoard3651Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3651", "Site B3651", "Site C3651", "=D3651"):
            self.post_ok("/sites", {"name": name, **SITE, "opened_date": "2025-01-01"})
        self.summary(1, 2026, "<Boss3651>", "2027-01-15")
        self.summary(2, 2026, "", "")
        self.summary(3, 2025, "Old3651", "2026-01-15")
        self.summary(4, 2026, "Dee3651", "2027-01-20")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def summary(self, site: int, year: int, by: str, when: str) -> None:
        self.post_ok(
            f"/forms/300a?site={site}&year={year}",
            {
                "annual_average_employees": "10",
                "total_hours_worked": "20000",
                "certified_by": by,
                "certified_title": "Manager3651" if by else "",
                "certified_phone": "5553651" if by else "",
                "certified_date": when,
                "change_reason": "",
            },
        )

    def test_board_matches_hand_calc_and_moves(self) -> None:
        body = self.get_ok("/year-board?year=2026")
        for text in (
            "sites: 4",
            "summaries present: 3",
            "certified: 2",
            "draft: 1",
            "missing: 1",
            "certified share: 50.00%",
            "other-year summaries: 1",
            "Site A3651",
            "&lt;Boss3651&gt;",
            "2027-01-15",
            "Site B3651",
            "Site C3651",
            "no 2026 summary",
            "=D3651",
        ):
            self.assertIn(text, body)
        self.assertNotIn("<Boss3651>", body)

        status, _h, raw = self.c.request("GET", "/year-board.csv?year=2026")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(raw))))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == "2026" for r in rows[1:]), rows)
        self.assertIn("'=D3651", str(raw))

        self.summary(2, 2026, "Bee3651", "2027-02-01")
        body = self.get_ok("/year-board?year=2026")
        self.assertIn("certified: 3", body)
        self.assertIn("draft: 0", body)
        self.assertIn("missing: 1", body)
        self.assertIn("certified share: 75.00%", body)

    def test_no_year_and_bad_year(self) -> None:
        body = self.get_ok("/year-board")
        self.assertIn("sites: 4", body)
        self.assertIn("certified share: undefined", body)
        body = self.get_ok("/year-board.csv")
        self.assertIn("year is empty", body)
        body = self.get_ok("/year-board?year=20x6")
        self.assertIn("20x6", body)
        self.assertNotIn("certified share:", body)


if __name__ == "__main__":
    unittest.main()
