"""Agent board: exposure samples per agent at a date.

Hand calculation first (README, Exposure monitoring: the limit
on each sample is the one entered from the standard cited
there, e.g. silica 29 CFR 1926.1153 / noise 1926.52; the
program holds no limit and sets no sampling frequency, so the
agent is read as recorded and no quota is assumed), as of
2027-02-10:
- =Silica4043 <b>dust</b>: EX1-4043 site A 2027-01-20 62/50
  over, converted; EX3-4043 site A 2027-01-25 50/50 at;
  EX2-4043 site B 2027-02-01 40/50 under; EXW-4043 withdrawn
  over (apart); EXF-4043 2027-02-15 after (apart). Live 3,
  over 1, at 1, under 1, share 33.33%, samplers 2, sites 2,
  task areas 2, highest EX1-4043 124.00%, over without action
  0, latest EX2-4043 on 2027-02-01, 9 days before.
- Noise4043: EX4-4043 site A 2027-01-30 99/90 over, no
  action; EX5-4043 site B 2027-02-05 81/90 under. Live 2,
  over 1, under 1, share 50.00%, samplers 2, sites 2, task
  areas 1, highest EX4-4043 110.00%, over without action 1,
  latest EX5-4043, 5 days before.
- Lead4043: only withdrawn EX6-4043 (apart). Live 0, share
  undefined, no live sample by then.
Totals: agents 3, samples 5, over 2, at 1, under 2, over
share 40.00%, over without action 1, withdrawn 2, after
as-of 1. CSV header + 3 rows, asof in every row, formula
agent escaped. Adding an under-limit silica sample on the
exposure screen moves the board: samples 6, over share
33.33%.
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
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"
SILICA = "=Silica4043 <b>dust</b>"


class AgentBoard4043Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A4043", "Site B4043"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add(sample_id="EX1-4043", sampled_by="Mona4043")
        self.add(
            sample_id="EX3-4043",
            sampled_by="Omar4043",
            task_area="Grinding bay",
            measured_value="50",
            sampled_date="2027-01-25",
        )
        self.add(
            sample_id="EX2-4043",
            site_id="2",
            sampled_by="Mona4043",
            measured_value="40",
            sampled_date="2027-02-01",
        )
        self.add(
            sample_id="EXW-4043",
            sampled_by="Mona4043",
            measured_value="70",
            sampled_date="2027-01-22",
        )
        self.add(
            sample_id="EXF-4043",
            sampled_by="Mona4043",
            measured_value="70",
            sampled_date="2027-02-15",
        )
        self.add(
            sample_id="EX4-4043",
            agent="Noise4043",
            task_area="Plant room",
            sampled_by="Omar4043",
            measured_value="99",
            unit="dBA",
            limit_value="90",
            sampled_date="2027-01-30",
            limit_basis="29 CFR 1926.52, entered by manager",
        )
        self.add(
            sample_id="EX5-4043",
            site_id="2",
            agent="Noise4043",
            task_area="Plant room",
            sampled_by="Mona4043",
            measured_value="81",
            unit="dBA",
            limit_value="90",
            sampled_date="2027-02-05",
            limit_basis="29 CFR 1926.52, entered by manager",
        )
        self.add(
            sample_id="EX6-4043",
            agent="Lead4043",
            sampled_by="Sara4043",
            measured_value="70",
            sampled_date="2027-02-02",
        )
        self.post_ok(
            f"/exposure/{self.pk('EX1-4043')}",
            {
                "form": "convert",
                "title": "Wet cutting4043",
                "owner": "Nadia4043",
                "due_date": "2027-02-20",
            },
        )
        for sample_id in ("EXW-4043", "EX6-4043"):
            self.post_ok(
                f"/exposure/{self.pk(sample_id)}",
                {
                    "form": "withdraw",
                    "reason": "Wrong lab4043",
                    "actor": "Dina4043",
                    "event_date": "2027-02-03",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, q: str, p: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(q, p).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def add(self, **over: str) -> None:
        fields = {
            "sample_id": "EX1-4043",
            "site_id": "1",
            "agent": SILICA,
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-20",
            "sampled_by": "Lab4043",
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

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/agent-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Agent board",
            "agents: 3",
            "samples: 5",
            "over limit: 2",
            "at limit: 1",
            "under limit: 2",
            "over share: 40.00%",
            "over without action: 1",
            "withdrawn samples: 2",
            "after as-of: 1",
            "33.33%",
            "50.00%",
            "undefined",
            "&lt;b&gt;dust&lt;/b&gt;",
            "highest EX1-4043 at 124.00% of limit",
            "highest EX4-4043 at 110.00% of limit",
            "EX2-4043",
            "9 days before",
            "5 days before",
            "no live sample by then",
            "/agent-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/agent-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Silica4043", text)
        self.add(
            sample_id="EX7-4043",
            sampled_by="Omar4043",
            measured_value="30",
            sampled_date="2027-02-06",
        )
        moved = self.board()
        self.assertIn("samples: 6", moved)
        self.assertIn("over share: 33.33%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("over share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("samples:", bad)
        _status, _h, text = self.c.request("GET", "/agent-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
