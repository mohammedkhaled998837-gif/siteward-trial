"""Certifier board: 300A certifications per certifier at a date.

Hand calculation first (README, Form 300A: 29 CFR 1904.32 a
company executive certifies the annual summary; no certifier
quota or share target is set, so none is assumed), as of
2028-02-10:
- "=Mona3985 <b>exec</b>": site 1 year 2026 certified
  2027-01-15 President; site 2 year 2026 certified 2027-01-20
  President; site 1 year 2027 certified 2028-03-01, after.
  Live 2, share of live 66.67%, sites 2, years 1, titles 1,
  latest site 2 year 2026 on 2027-01-20, 386 days before.
- Omar3985: site 2 year 2027 certified 2028-02-01 Director.
  Live 1, share 33.33%, latest 9 days before.
- Sara3985: site 1 year 2025 certified 2028-02-20 only, after.
  Live 0, share undefined, no live certification by then.
- Site 2 year 2025 has figures but no certifier: uncertified 1,
  never merged into a person.
Totals: certifiers 3, live certifications 3, after the date 2,
uncertified summaries 1. CSV header + 3 rows, asof in every
row, formula certifier escaped. Certifying site 2 year 2025
from its 300A screen by Sara3985 on 2028-02-09 moves the
board: live 4, Sara live 1 share 25.00%, Mona share 50.00%,
Omar share 25.00%, uncertified 0.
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

ASOF = "2028-02-10"
MONA = "=Mona3985 <b>exec</b>"


class CertifierBoard3985Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 3, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co3985",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Site A3985", "Site B3985"):
            self.post_ok("/sites", {"name": name, **SITE, "opened_date": "2025-01-01"})
        self.certify(1, 2026, MONA, "President", "2027-01-15")
        self.certify(2, 2026, MONA, "President", "2027-01-20")
        self.certify(1, 2027, MONA, "President", "2028-03-01")
        self.certify(2, 2027, "Omar3985", "Director", "2028-02-01")
        self.certify(1, 2025, "Sara3985", "Manager", "2028-02-20")
        self.post_ok(
            "/forms/300a?site=2&year=2025",
            {
                "annual_average_employees": "8",
                "total_hours_worked": "13800",
                "certified_by": "",
                "certified_title": "",
                "certified_phone": "",
                "certified_date": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def certify(self, site: int, year: int, by: str, title: str, when: str) -> None:
        self.post_ok(
            f"/forms/300a?site={site}&year={year}",
            {
                "annual_average_employees": "8",
                "total_hours_worked": "13800",
                "certified_by": by,
                "certified_title": title,
                "certified_phone": "512-555-0100",
                "certified_date": when,
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/certifier-board?asof={ASOF}")
        for needle in (
            "certifiers: 3",
            "live certifications: 3",
            "after the date: 2",
            "uncertified summaries: 1",
            "=Mona3985 &lt;b&gt;exec&lt;/b&gt;",
            "2 live · 2 sites · 1 years · 1 titles",
            "66.67%",
            "386 days",
            "Omar3985",
            "33.33%",
            "9 days",
            "Sara3985",
            "no live certification by then",
            "undefined",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("<b>exec</b>", body)
        _status, _h, text = self.c.request("GET", f"/certifier-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        self.assertIn("'=Mona3985", text)
        self.certify(2, 2025, "Sara3985", "Manager", "2028-02-09")
        moved = self.get_ok(f"/certifier-board?asof={ASOF}")
        for needle in (
            "live certifications: 4",
            "uncertified summaries: 0",
            "1 live · 1 sites · 1 years · 1 titles",
            "25.00%",
            "50.00%",
        ):
            self.assertIn(needle, moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/certifier-board")
        self.assertIn("certifiers: 3", body)
        self.assertIn("no date is assumed", body)
        self.assertIn("share: undefined", body)
        bad = self.get_ok("/certifier-board?asof=2028-13-40")
        self.assertIn("2028-13-40", bad)
        self.assertIn("No counts are shown", bad)
        _status, _h, text = self.c.request("GET", "/certifier-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
