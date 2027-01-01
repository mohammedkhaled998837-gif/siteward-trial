"""Sampler board counts a respelled sampler once, counts stand.

Hand calculation first (as-of 2027-02-10): "Mona 105000"
EX-105000A site A Silica 105000 62/50 over on 2027-01-20;
"mona  105000" (same sampler respelled) EX-105000B site B
agent "silica  105000" 40/50 under on 2027-02-01;
Omar105000 EX-105000C 50/50 at limit on 2027-02-05.
Totals: samplers 2 not 3, samples 3, over 1, at 1, under 1,
over share 33.33%, over without action 1, withdrawn 0, after 0.
Mona row (first spelling stands): 2 samples, 1 over, 0 at,
1 under, share 50.00%, agents 1, sites 2, highest EX-105000A
at 124.00%, latest EX-105000B on 2027-02-01, 9 days before.
CSV: header + 2 rows, "Mona 105000" once, samples sum to 3.
Adding EX-105000D by "MONA 105000" 30/50 under on 2027-02-06
moves the board: samples 4, over share 25.00%, samplers
still 2, Mona 3 samples, share 33.33%.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class SamplerBoardRespelledWd105000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A105000", "Site B105000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add(sample_id="EX-105000A", sampled_by="Mona 105000")
        self.add(
            sample_id="EX-105000B",
            site_id="2",
            agent="silica  105000",
            sampled_by="mona  105000",
            measured_value="40",
            sampled_date="2027-02-01",
        )
        self.add(
            sample_id="EX-105000C",
            sampled_by="Omar105000",
            measured_value="50",
            sampled_date="2027-02-05",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, **over: str) -> None:
        fields = {
            "sample_id": "EX-105000A",
            "site_id": "1",
            "agent": "Silica 105000",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-20",
            "sampled_by": "Mona 105000",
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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/sampler-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_sampler_counted_once(self) -> None:
        body = self.board()
        for needle in (
            "samplers: 2",
            "samples: 3",
            "over limit: 1",
            "at limit: 1",
            "under limit: 1",
            "over share: 33.33%",
            "over without action: 1",
            "Mona 105000",
            "2 samples · 1 over limit · 0 at limit · 1 under limit",
            "1 agents · 2 sites",
            "50.00%",
            "highest EX-105000A at 124.00% of limit",
            "latest EX-105000B on 2027-02-01, 9 days before",
            "Omar105000",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 105000"), 1)

        status, _h, text = self.c.request("GET", f"/sampler-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 105000"), 1)

        self.add(
            sample_id="EX-105000D",
            sampled_by="MONA 105000",
            measured_value="30",
            sampled_date="2027-02-06",
        )
        moved = self.board()
        self.assertIn("samplers: 2", moved)
        self.assertIn("samples: 4", moved)
        self.assertIn("over share: 25.00%", moved)
        self.assertIn("3 samples · 1 over limit", moved)


if __name__ == "__main__":
    unittest.main()
