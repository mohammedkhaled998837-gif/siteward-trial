"""Exposure board counts a respelled agent once.

Hand calculation first, as of 2027-02-10, site Alpha7401, limits
entered per sample: EX-A7401 agent "Silica 7401" 62/50 = 124.00%
over on 2027-01-06; EX-B7401 same agent respelled "silica  7401"
25/50 = 50.00% under on 2027-01-10; EX-C7401 agent Noise7401
88/90 = 97.78% under on 2027-01-20. Expected sites 1, samples 3,
over 1, at 0, under 2, over share 33.33%, highest EX-A7401 at
124.00%, agent list "Silica 7401: 2" once and "Noise7401: 1".
CSV header + 1 row, samples 3. Adding EX-D7401 agent
"SILICA 7401" 50/50 at limit on 2027-02-01: samples 4, over 1,
at 1, under 2, over share 25.00%, "Silica 7401: 3" still once.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_exposure_board3411 import SITE
from tests.test_import_form_bugs import Client

BOARD = "/exposure-board?asof=2027-02-10"


class ExposureBoardAgentRespelledWatchdog0740a1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        self.post_ok("/sites", {"name": "Alpha7401", **SITE})
        conn = sqlite3.connect(self.db)
        self.site_id = str(
            conn.execute("SELECT id FROM sites WHERE name='Alpha7401'").fetchone()[0]
        )
        conn.close()
        self.add("EX-A7401", "Silica 7401", "62", "50", "2027-01-06")
        self.add("EX-B7401", "silica  7401", "25", "50", "2027-01-10")
        self.add("EX-C7401", "Noise7401", "88", "90", "2027-01-20")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def add(
        self, sample_id: str, agent: str, measured: str, limit: str, day: str
    ) -> None:
        self.post_ok(
            "/exposure",
            {
                "sample_id": sample_id,
                "site_id": self.site_id,
                "agent": agent,
                "task_area": "Cutting bay7401",
                "sampled_date": day,
                "sampled_by": "Lab7401",
                "worker_or_area": "Operator7401",
                "measured_value": measured,
                "unit": "ug/m3",
                "limit_value": limit,
                "limit_basis": "entered by manager7401",
                "averaging_period": "8-hour TWA",
                "notes": "",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_agent_counts_once(self) -> None:
        body = self.get_ok(BOARD)
        for needle in (
            "sites: 1",
            "samples: 3",
            "over limit: 1",
            "at limit: 0",
            "under limit: 2",
            "over share: 33.33%",
            "highest EX-A7401 at 124.00% of limit",
            "<li>Silica 7401: 2</li>",
            "<li>Noise7401: 1</li>",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Silica 7401"), 1)
        self.assertNotIn("silica  7401", body)
        rows = list(
            csv.reader(io.StringIO(self.get_ok("/exposure-board.csv?asof=2027-02-10")))
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][1:4], ["Alpha7401", "3", "1"])
        self.assertEqual(rows[1][6], "33.33%")

        self.add("EX-D7401", "SILICA 7401", "50", "50", "2027-02-01")
        moved = self.get_ok(BOARD)
        for needle in (
            "samples: 4",
            "at limit: 1",
            "over share: 25.00%",
            "<li>Silica 7401: 3</li>",
        ):
            self.assertIn(needle, moved)
        self.assertEqual(moved.count("Silica 7401"), 1)


if __name__ == "__main__":
    unittest.main()
