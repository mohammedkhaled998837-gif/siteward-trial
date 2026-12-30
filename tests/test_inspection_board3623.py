"""Inspection board: rounds per site at an entered date.

Hand calculation first (1926.20(b)(2); no deadline is assumed
beyond the round dates entered), as of 2027-02-10:
- Site A3623: done 2027-02-01, planned 2027-02-05 (5 days past
  its date), planned 2027-02-10 (due today). Live 3, done share
  1/3 = 33.33%. Observations: open since 2027-02-03 (age 7),
  one closed, one withdrawn apart.
- Site B3623: two done rounds, share 100.00%, one open obs.
- Site C3623: only a planned round 2027-02-15, after as-of,
  enters no count; no live round, share undefined.
- Site =D3623: one done round, share 100.00%, one withdrawn
  round apart.
Totals: sites 4, with live round 3, without 1, live 6, done 4,
planned past date 1, due today 1, done share 66.67%, open
observations 2, closed 1, withdrawn rounds 1, withdrawn
observations 1, dated after as-of 1, oldest open observation
age 7 days. CSV header + 4 rows, asof every row, formula site
escaped. Recording a done round on A moves live to 7, done 5.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_first_aid_board3512 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class InspectionBoard3623Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3623", "Site B3623", "Site C3623", "=D3623"):
            self.post_ok("/sites", {"name": name, **SITE})
        a_done = self.round("1", "2027-02-01", "done")
        self.round("1", "2027-02-05", "planned")
        self.round("1", "2027-02-10", "planned")
        b_done = self.round("2", "2027-02-02", "done")
        self.round("2", "2027-02-09", "done")
        self.round("3", "2027-02-15", "planned")
        self.round("4", "2027-02-03", "done")
        withdrawn = self.round("4", "2027-01-20", "done")
        self.post_ok(f"/inspections/{withdrawn}/withdraw", {"reason": "Duplicate3623"})
        self.obs(a_done, "2027-02-03", "<b>open A3623</b>")
        closed = self.obs(a_done, "2027-02-04", "closed A3623")
        self.post_ok(f"/observations/{closed}/close", {"closure_note": "Fixed3623"})
        gone = self.obs(a_done, "2027-02-04", "withdrawn A3623")
        self.post_ok(f"/observations/{gone}/withdraw", {"reason": "Wrong3623"})
        self.obs(b_done, "2027-02-06", "open B3623")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def round(self, site_id: str, day: str, status: str) -> int:
        self.post_ok(
            "/inspections",
            {
                "site_id": site_id,
                "inspection_date": day,
                "inspector": "Nadia3623",
                "area": "Area3623",
                "status": status,
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM inspections").fetchone()
        conn.close()
        return int(row[0])

    def obs(self, inspection_id: int, day: str, description: str) -> int:
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": "Nadia3623",
                "location": "Gate3623",
                "severity": "high3623",
                "description": description,
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM observations").fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/inspection-board?asof={ASOF}")
        for needle in (
            "Inspection board",
            "sites: 4",
            "with live round: 3",
            "without live round: 1",
            "live: 6",
            "done: 4",
            "planned past date: 1",
            "due today: 1",
            "done share: 66.67%",
            "open observations: 2",
            "closed observations: 1",
            "withdrawn rounds: 1",
            "withdrawn observations: 1",
            "dated after as-of: 1",
            "33.33%",
            "100.00%",
            "undefined",
            "no live round",
            "&lt;b&gt;open A3623&lt;/b&gt;",
            "7 days open",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/inspection-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=D3623", text)
        self.round("1", "2027-02-10", "done")
        moved = self.get_ok(f"/inspection-board?asof={ASOF}")
        self.assertIn("live: 7", moved)
        self.assertIn("done: 5", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/inspection-board")
        self.assertIn("live: 7", body)
        self.assertIn("undefined", body)
        bad = self.get_ok("/inspection-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("done share:", bad)
        refused = self.get_ok("/inspection-board.csv")
        self.assertIn("asof is empty", refused)


if __name__ == "__main__":
    unittest.main()
