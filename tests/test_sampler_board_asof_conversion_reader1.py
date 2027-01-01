"""Sampler board: a conversion counts from its own day, not before.

Hand calculation first (real workday, reader round 73): Mona
samples silica on 2027-01-20, measured 62 against the entered
limit 50, so 62/50 = 124.00% of limit, over limit. The manager
reads the sampler board as of 2027-02-10, then converts the
exceedance to a corrective action on 2027-02-12 (the action's
created_date).
- As of 2027-02-10 the conversion has not happened yet:
  samples 1, over limit 1, over share 100.00%, over without
  action 1, latest EX-R73 on 2027-01-20, 21 days before.
  Screen and CSV agree.
- As of 2027-02-12: samples 1, over limit 1, over without
  action 0.
Reading the board again as of 2027-02-10 after the conversion
must still show the 2027-02-10 figures; today's conversion does
not rewrite that day.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client


class SamplerBoardAsofConversionReader1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 20)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok("/sites", {"name": "Site R73", **SITE})
        self.post_ok(
            "/exposure",
            {
                "sample_id": "EX-R73",
                "site_id": "1",
                "agent": "Silica R73",
                "task_area": "Cutting bay R73",
                "sampled_date": "2027-01-20",
                "sampled_by": "Mona R73",
                "worker_or_area": "Operator R73",
                "measured_value": "62",
                "unit": "ug/m3",
                "limit_value": "50",
                "limit_basis": "29 CFR 1926.1153 PEL, entered by manager",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        self.sample_pk = int(
            conn.execute(
                "SELECT id FROM exposure_samples WHERE sample_id='EX-R73'"
            ).fetchone()[0]
        )
        conn.close()

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def board(self, asof: str) -> str:
        status, _h, body = self.c.request("GET", f"/sampler-board?asof={asof}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_conversion_counts_from_its_own_day(self) -> None:
        self.today = date(2027, 2, 12)
        self.post_ok(
            f"/exposure/{self.sample_pk}",
            {
                "form": "convert",
                "title": "Wet cutting R73",
                "owner": "Nadia R73",
                "due_date": "2027-02-20",
            },
        )
        before = self.board("2027-02-10")
        for needle in (
            "samples: 1",
            "over limit: 1",
            "over share: 100.00%",
            "over without action: 1",
            "highest EX-R73 at 124.00% of limit",
            "21 days before",
        ):
            self.assertIn(needle, before)
        status, _h, text = self.c.request("GET", "/sampler-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(
            rows[1],
            [
                "2027-02-10",
                "Mona R73",
                "1",
                "1",
                "0",
                "0",
                "100.00%",
                "1",
                "0",
                "0",
                "1",
                "1",
                "EX-R73",
                "124.00",
                "EX-R73",
                "2027-01-20",
            ],
        )
        on_day = self.board("2027-02-12")
        for needle in ("samples: 1", "over limit: 1", "over without action: 0"):
            self.assertIn(needle, on_day)


if __name__ == "__main__":
    unittest.main()
