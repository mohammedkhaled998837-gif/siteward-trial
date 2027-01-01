"""Exposure board: samples per site as of a chosen day.

Hand calculation first (as of 2027-02-01; limits are the ones
entered per sample from the cited standard, e.g. silica PEL
29 CFR 1926.1153 / noise 1926.52, program holds none):
- =Site A3411: EX-A1 silica 62/50=124.00% over, converted;
  EX-A2 noise 88/90=97.78% under; EX-A3 silica 50/50=100.00% at;
  EX-AW withdrawn over (apart); EX-AF 2027-02-05 after (apart).
  Samples 3, over 1, at 1, under 1, over share 33.33%, latest
  2027-01-20, highest EX-A1 124.00%, over with action 1, over
  without action 0, agents silica 2 / noise 1.
- Site B3411: EX-B1 60/50=120.00% over, no action. Samples 1,
  over 1, share 100.00%, over without action 1.
- Site C3411: no sample, share undefined.
Totals: sites 3, with a sample 2, without 1, samples 4, over 2,
at 1, under 1, over share 50.00%, withdrawn 1, after as-of 1,
over without action 1.
CSV header + 3 rows, formula site escaped, as-of named.
Converting EX-B1 on exposure screen: over without action 1->0.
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

SITE = {
    "street_address": "1 Dock Rd",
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
}


class ExposureBoard3411Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 2, 1)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        for name in ("=Site A3411", "Site B3411", "Site C3411"):
            self.post_ok("/sites", {"name": name, **SITE})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def add(self, **over: str) -> None:
        fields = {
            "sample_id": "EX-A1",
            "site_id": "1",
            "agent": "Silica3411",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-06",
            "sampled_by": "Lab3411",
            "worker_or_area": "Operator",
            "measured_value": "62",
            "unit": "ug/m3",
            "limit_value": "50",
            "limit_basis": "29 CFR 1926.1153 PEL, entered by manager",
            "averaging_period": "8-hour TWA",
            "notes": "",
        }
        fields.update(over)
        self.post_ok("/exposure", fields)

    def pk(self, sample_id: str) -> int:
        return int(
            self.sql("SELECT id FROM exposure_samples WHERE sample_id=?", (sample_id,))[
                0
            ][0]
        )

    def test_board_csv_and_screen_moves_it(self) -> None:
        self.add()
        self.add(
            sample_id="EX-A2",
            agent="Noise3411",
            measured_value="88",
            unit="dBA",
            limit_value="90",
            sampled_date="2027-01-10",
            limit_basis="29 CFR 1926.52, entered by manager",
        )
        self.add(sample_id="EX-A3", measured_value="50", sampled_date="2027-01-20")
        self.add(sample_id="EX-AW", measured_value="70", sampled_date="2027-01-12")
        self.today = date(2027, 2, 6)
        self.add(sample_id="EX-AF", measured_value="70", sampled_date="2027-02-05")
        self.today = date(2027, 2, 1)
        self.add(
            sample_id="EX-B1",
            site_id="2",
            measured_value="60",
            sampled_date="2027-01-15",
        )
        self.post_ok(
            f"/exposure/{self.pk('EX-A1')}",
            {
                "form": "convert",
                "title": "Wet cutting",
                "owner": "Nadia3411",
                "due_date": "2027-02-10",
            },
        )
        self.post_ok(
            f"/exposure/{self.pk('EX-AW')}",
            {
                "form": "withdraw",
                "reason": "Wrong lab",
                "actor": "Dina3411",
                "event_date": "2027-01-13",
            },
        )

        body = self.get_ok("/exposure-board?asof=2027-02-01")
        for needle in (
            "sites: 3",
            "with a sample: 2",
            "without a sample: 1",
            "samples: 4",
            "over limit: 2",
            "at limit: 1",
            "under limit: 1",
            "over share: 50.00%",
            "withdrawn samples: 1",
            "samples after as-of: 1",
            "over without action: 1",
            "samples: 3",
            "over share: 33.33%",
            "latest sample 2027-01-20",
            "highest EX-A1 at 124.00% of limit",
            "over with action: 1",
            "Silica3411: 2",
            "Noise3411: 1",
            "over share: 100.00%",
            "no sample recorded by this day",
            "over share: undefined",
            "/exposure-board.csv?asof=2027-02-01",
        ):
            self.assertIn(needle, body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok("/exposure-board.csv?asof=2027-02-01")))
        )
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][0], "asof")
        by_site = {r[1]: r for r in rows[1:]}
        self.assertIn("'=Site A3411", by_site)
        a = by_site["'=Site A3411"]
        self.assertEqual(a[0], "2027-02-01")
        self.assertEqual(a[2:6], ["3", "1", "1", "1"])
        self.assertIn("33.33%", a)
        c = by_site["Site C3411"]
        self.assertIn("undefined", c)

        self.post_ok(
            f"/exposure/{self.pk('EX-B1')}",
            {
                "form": "convert",
                "title": "Ventilation",
                "owner": "Nadia3411",
                "due_date": "2027-02-12",
            },
        )
        body = self.get_ok("/exposure-board?asof=2027-02-01")
        self.assertIn("over without action: 0", body)
