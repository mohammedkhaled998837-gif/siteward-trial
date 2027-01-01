"""Agent board counts a respelled agent once (wd74000).

Hand calculation first, as of 2027-02-10 (today 2027-02-25):
EX-74000 agent "Silica 74000", task "Cutting 74000", sampler
"Mona 74000", 2027-01-20, 62/50 over at 124.00%. EX-74001 agent
"silica  74000" (same agent respelled), task "cutting  74000",
sampler "mona  74000", 2027-02-01, 40/50 under. EX-74002 agent
"Noise 74000", 2027-01-30, 99/90 over. Board: agents 2,
samples 3, over 2, under 1, over share 66.67%. Silica row,
first spelling standing: 2 samples, 1 over, 1 under, 1 sampler,
1 site, 1 task area, share 50.00%, highest EX-74000 at
124.00%, latest EX-74001 on 2027-02-01, 9 days before. CSV
header + 2 rows, silica named once, samples sum to 3.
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


class AgentBoardRespelledWd74000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        self.post_ok("/sites", {"name": "Site 74000", **SITE})
        self.add(sample_id="EX-74000")
        self.add(
            sample_id="EX-74001",
            agent="silica  74000",
            task_area="cutting  74000",
            sampled_by="mona  74000",
            measured_value="40",
            sampled_date="2027-02-01",
        )
        self.add(
            sample_id="EX-74002",
            agent="Noise 74000",
            task_area="Plant 74000",
            sampled_by="Omar74000",
            measured_value="99",
            unit="dBA",
            limit_value="90",
            sampled_date="2027-01-30",
            limit_basis="29 CFR 1926.52, entered by manager",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, **over: str) -> None:
        fields = {
            "sample_id": "EX-74000",
            "site_id": "1",
            "agent": "Silica 74000",
            "task_area": "Cutting 74000",
            "sampled_date": "2027-01-20",
            "sampled_by": "Mona 74000",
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

    def test_respelled_agent_is_one_row(self) -> None:
        status, _h, body = self.c.request("GET", "/agent-board?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "agents: 2",
            "samples: 3",
            "over limit: 2",
            "under limit: 1",
            "over share: 66.67%",
            "Silica 74000",
            "2 samples · 1 over limit · 0 at limit · 1 under limit",
            "1 samplers · 1 sites · 1 task areas",
            "50.00%",
            "highest EX-74000 at 124.00% of limit",
            "latest EX-74001 on 2027-02-01, 9 days before",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("silica  74000", body)
        status, _h, text = self.c.request("GET", "/agent-board.csv?asof=2027-02-10")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Silica 74000"), 1)


if __name__ == "__main__":
    unittest.main()
