"""Certifier board: a respelled certifier is one row, counts stand.

Hand calculation first (today 2028-03-10, board as of
2028-02-10, summaries certified on the 300A screen, two sites):
- "Mona 76000" site 1 year 2026 certified 2027-01-15,
  title President.
- "mona  76000" (lowercase, double space -- the same certifier
  respelled) site 2 year 2026 certified 2027-01-20, title
  "president" (same title respelled).
- Omar76000 site 2 year 2027 certified 2028-02-01, Director.
Board: certifiers 2 (not 3), live certifications 3, after the
date 0, uncertified summaries 0. Mona's row: 2 live, 2 sites,
1 years, 1 titles, share 66.67%, latest Site B76000 year 2026
certified 2027-01-20, 386 days before. Omar: 1 live, share
33.33%, 9 days before. No-as-of stub also certifiers 2. CSV
header + 2 rows, "Mona 76000" once, live sums to 3.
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


class CertifierBoardRespelledWd76000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2028, 3, 10)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Co76000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        for name in ("Site A76000", "Site B76000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.certify(1, 2026, "Mona 76000", "President", "2027-01-15")
        self.certify(2, 2026, "mona  76000", "president", "2027-01-20")
        self.certify(2, 2027, "Omar76000", "Director", "2028-02-01")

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

    def test_respelled_certifier_counts_once(self) -> None:
        body = self.get_ok(f"/certifier-board?asof={ASOF}")
        for needle in (
            "certifiers: 2",
            "live certifications: 3",
            "after the date: 0",
            "uncertified summaries: 0",
            "Mona 76000",
            "2 live · 2 sites · 1 years · 1 titles",
            "66.67%",
            "386 days",
            "Omar76000",
            "33.33%",
            "9 days",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  76000", body)
        stub = self.get_ok("/certifier-board")
        self.assertIn("certifiers: 2", stub)
        self.assertNotIn("mona  76000", stub)
        _status, _h, text = self.c.request("GET", f"/certifier-board.csv?asof={ASOF}")
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([row[1] for row in rows[1:]].count("Mona 76000"), 1)
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 3)


if __name__ == "__main__":
    unittest.main()
