"""Sampler board: exposure samples per sampler at a date.

Hand calculation first (README, Exposure monitoring: the limit
on each sample is the one entered from the standard cited
there, e.g. silica 29 CFR 1926.1153 / noise 1926.52; the
program holds no limit and sets no sampling frequency, so the
sampler is read as recorded and no quota is assumed), as of
2027-02-10:
- =Mona3834 <b>Lab</b>: EX1-3834 site A 2027-01-20 silica
  62/50 over, converted on 2027-02-25 (after the as-of
  date, so still over without action on 2027-02-10); EX3-3834 site A 2027-01-25 silica
  50/50 at; EX2-3834 site B 2027-02-01 noise 88/90 under;
  EXW-3834 withdrawn over (apart); EXF-3834 2027-02-15 after
  (apart). Live 3, over 1, at 1, under 1, share 33.33%,
  agents 2, sites 2, highest EX1-3834 124.00%, over without
  action 1, latest EX2-3834 on 2027-02-01, 9 days before.
- Omar3834: EX4-3834 site A 2027-01-30 silica 60/50 over, no
  action; EX5-3834 site A 2027-02-05 silica 40/50 under.
  Live 2, over 1, under 1, share 50.00%, agents 1, sites 1,
  highest EX4-3834 120.00%, over without action 1, latest
  EX5-3834, 5 days before.
- Sara3834: only withdrawn EX6-3834 (apart). Live 0, share
  undefined, no live sample by then.
Totals: samplers 3, samples 5, over 2, at 1, under 2, over
share 40.00%, over without action 2, withdrawn 2, after
as-of 1. CSV header + 3 rows, asof in every row, formula
sampler escaped. Adding an under-limit Omar3834 sample on
the exposure screen moves the board: samples 6, over share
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
MONA = "=Mona3834 <b>Lab</b>"


class SamplerBoard3834Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3834", "Site B3834"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.add(sample_id="EX1-3834", sampled_by=MONA)
        self.add(
            sample_id="EX3-3834",
            sampled_by=MONA,
            measured_value="50",
            sampled_date="2027-01-25",
        )
        self.add(
            sample_id="EX2-3834",
            site_id="2",
            agent="Noise3834",
            sampled_by=MONA,
            measured_value="88",
            unit="dBA",
            limit_value="90",
            sampled_date="2027-02-01",
            limit_basis="29 CFR 1926.52, entered by manager",
        )
        self.add(
            sample_id="EXW-3834",
            sampled_by=MONA,
            measured_value="70",
            sampled_date="2027-01-22",
        )
        self.add(
            sample_id="EXF-3834",
            sampled_by=MONA,
            measured_value="70",
            sampled_date="2027-02-15",
        )
        self.add(
            sample_id="EX4-3834",
            sampled_by="Omar3834",
            measured_value="60",
            sampled_date="2027-01-30",
        )
        self.add(
            sample_id="EX5-3834",
            sampled_by="Omar3834",
            measured_value="40",
            sampled_date="2027-02-05",
        )
        self.add(
            sample_id="EX6-3834",
            sampled_by="Sara3834",
            measured_value="70",
            sampled_date="2027-02-02",
        )
        self.post_ok(
            f"/exposure/{self.pk('EX1-3834')}",
            {
                "form": "convert",
                "title": "Wet cutting3834",
                "owner": "Nadia3834",
                "due_date": "2027-02-20",
            },
        )
        for sample_id in ("EXW-3834", "EX6-3834"):
            self.post_ok(
                f"/exposure/{self.pk(sample_id)}",
                {
                    "form": "withdraw",
                    "reason": "Wrong lab3834",
                    "actor": "Dina3834",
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
            "sample_id": "EX1-3834",
            "site_id": "1",
            "agent": "Silica3834",
            "task_area": "Cutting bay",
            "sampled_date": "2027-01-20",
            "sampled_by": "Lab3834",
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
        status, _h, body = self.c.request("GET", f"/sampler-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Sampler board",
            "samplers: 3",
            "samples: 5",
            "over limit: 2",
            "at limit: 1",
            "under limit: 2",
            "over share: 40.00%",
            "over without action: 2",
            "withdrawn samples: 2",
            "after as-of: 1",
            "33.33%",
            "50.00%",
            "undefined",
            "&lt;b&gt;Lab&lt;/b&gt;",
            "highest EX1-3834 at 124.00% of limit",
            "highest EX4-3834 at 120.00% of limit",
            "EX2-3834",
            "9 days before",
            "5 days before",
            "no live sample by then",
            "/sampler-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/sampler-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3834", text)
        self.add(
            sample_id="EX7-3834",
            sampled_by="Omar3834",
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
        _status, _h, text = self.c.request("GET", "/sampler-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
