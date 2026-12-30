"""Printed DAFW + printed restricted must equal printed DART.

Hand calculation first (Sheet5706). December probe: 30,000 hours,
H=1, I=1. Each part is exactly 1 x 200,000 / 30,000 = 6.666... and
DART is exactly 2 x 200,000 / 30,000 = 13.333..., so the printed
total is 13.33. Rounding each part alone gives 6.67 + 6.67 =
13.34, one cent over the printed total. The parts are allocated
in cents by largest remainder (each 666.66... cents, floor 666,
one cent to distribute, tie to the first line), so DAFW prints
6.67 and restricted prints 6.66: 6.67 + 6.66 = 13.33.

Opposite direction: 3,000 hours, H=2, I=2. Each part is exactly
2 x 200,000 / 3,000 = 133.333... (133.33 alone) and DART is
exactly 4 x 200,000 / 3,000 = 266.666..., printed 266.67.
Largest remainder gives DAFW 133.34 and restricted 133.33:
133.34 + 133.33 = 266.67.
"""

import csv
import io
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from decimal import Decimal

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_quarter_month import SITE_ANSWERS


def _screen_rate(body: str, label: str, count: int) -> str:
    match = re.search(
        rf"{label} rate = {count} × 200,000 ÷ [^<]+</th>\s*"
        r"<td><b>([^<]+)</b>",
        body,
    )
    assert match is not None, label
    return match.group(1)


class DartRoundingTests(unittest.TestCase):
    def _seed(self, hours: str, days_away: int, restricted: int) -> Client:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        client = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 5)))
        client.post(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Rounding Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "trir_numerator": "HIJ",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
            },
        )
        fields = dict(SITE_ANSWERS, name="Riverside Tower", opened_date="2026-01-01")
        client.post("/sites", fields)
        conn = sqlite3.connect(self.db)
        site = conn.execute("SELECT id FROM sites").fetchone()[0]
        conn.execute(
            "INSERT INTO hours_entries(employee_id,site_id,period_start,"
            "period_end,hours) VALUES('',?,'2026-12-01','2026-12-31',?)",
            (site, hours),
        )
        number = 0
        for outcome, count in (("H", days_away), ("I", restricted)):
            for _ in range(count):
                number += 1
                conn.execute(
                    "INSERT INTO incidents(case_number,employee_name,site_id,"
                    "incident_date,description,case_type,privacy_case,decided,"
                    "recordable,outcome,days_away,restriction_days) "
                    "VALUES(?,'Worker',?,'2026-12-10','case','injury',0,1,1,?,?,?)",
                    (
                        f"2026-{number:02d}",
                        site,
                        outcome,
                        1 if outcome == "H" else 0,
                        1 if outcome == "I" else 0,
                    ),
                )
        conn.commit()
        conn.close()
        return client

    def tearDown(self):
        os.unlink(self.db)

    def _check(self, hours, days_away, restricted, expected):
        client = self._seed(hours, days_away, restricted)
        dart = days_away + restricted
        status, _h, body = client.request(
            "GET", "/reports?start=2026-12-01&end=2026-12-31"
        )
        self.assertTrue(status.startswith("200"), status)
        screen = (
            _screen_rate(body, "DART", dart),
            _screen_rate(body, "DAFW", days_away),
            _screen_rate(body, "Restricted", restricted),
        )
        self.assertEqual(screen, expected)
        self.assertEqual(Decimal(screen[1]) + Decimal(screen[2]), Decimal(screen[0]))
        status, _h, body = client.request(
            "GET", "/reports.csv?start=2026-12-01&end=2026-12-31"
        )
        self.assertTrue(status.startswith("200"), status)
        row = next(csv.DictReader(io.StringIO(body)))
        downloaded = (row["dart_rate"], row["dafw_rate"], row["restricted_rate"])
        self.assertEqual(downloaded, expected)
        self.assertEqual(
            Decimal(downloaded[1]) + Decimal(downloaded[2]),
            Decimal(downloaded[0]),
        )

    def test_parts_rounded_down_to_printed_total(self):
        # 30,000 h, H=1, I=1: 6.67 + 6.66 = 13.33, not 13.34.
        self._check("30000", 1, 1, ("13.33", "6.67", "6.66"))

    def test_parts_rounded_up_to_printed_total(self):
        # 3,000 h, H=2, I=2: 133.34 + 133.33 = 266.67, not 266.66.
        self._check("3000", 2, 2, ("266.67", "133.34", "133.33"))

    def test_exact_parts_unchanged(self):
        # 20,000 h, H=2, I=3: 20.00 + 30.00 = 50.00.
        self._check("20000", 2, 3, ("50.00", "20.00", "30.00"))

    def test_single_part_unchanged(self):
        # 30,000 h, H=1, I=0: 6.67 + 0.00 = 6.67.
        self._check("30000", 1, 0, ("6.67", "6.67", "0.00"))


if __name__ == "__main__":
    unittest.main()
