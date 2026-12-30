"""Evidence board: photo/evidence coverage per site at a date.

Hand calculation first (README, Inspections: observations with
phone photos, original kept; Actions: closing requires evidence
photo/document and/or a closing note; no photo quota assumed),
as of 2027-02-10:
- Site A3680: live observations 2027-02-01 with a photo and
  2027-02-03 without, one withdrawn apart, one dated
  2027-02-15 after as-of apart. Live 2, with photo 1, without
  1, coverage 50.00%. Actions: two closed (one with an
  evidence file, one note only), one open. Closed 2, with
  evidence file 1, without 1, evidence share 50.00%.
- Site B3680: one live observation with a photo (coverage
  100.00%), one closed action with an evidence file (100.00%).
- Site =C3680: one live observation without a photo (0.00%),
  no closed action, evidence share undefined.
- Site D3680: nothing, both shares undefined.
Totals: sites 4, live observations 4, with photo 2, without 2,
photo coverage 50.00%, closed actions 3, with evidence file 2,
without 1, evidence share 66.67%, withdrawn observations 1,
dated after as-of 1, oldest live observation without a photo
2027-02-03 (7 days). CSV header + 4 rows, asof in every row,
formula site escaped. Closing the open A action with an
evidence file on the action screen moves the board: closed 4,
with evidence file 3, evidence share 75.00%.
"""

import base64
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

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)
ASOF = "2027-02-10"


class EvidenceBoard3680Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3680", "Site B3680", "=C3680", "Site D3680"):
            self.post_ok("/sites", {"name": name, **SITE})
        a_round = self.round("1")
        self.obs(a_round, "2027-02-01", "with photo A3680", photo=True)
        self.obs(a_round, "2027-02-03", "<b>no photo A3680</b>")
        gone = self.obs(a_round, "2027-02-04", "withdrawn A3680")
        self.post_ok(f"/observations/{gone}/withdraw", {"reason": "Wrong3680"})
        self.obs(a_round, "2027-02-15", "after as-of A3680")
        b_round = self.round("2")
        self.obs(b_round, "2027-02-05", "with photo B3680", photo=True)
        c_round = self.round("3")
        self.obs(c_round, "2027-02-06", "no photo C3680")
        self.close_action("1", "Guard A3680", evidence=True)
        self.close_action("1", "Brief A3680", evidence=False)
        self.open_action = self.action("1", "Inspect A3680")
        self.close_action("2", "Guard B3680", evidence=True)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields, files=None) -> None:
        status, _h, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def last_id(self, table: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(f"SELECT MAX(id) FROM {table}").fetchone()
        conn.close()
        return int(row[0])

    def round(self, site_id: str) -> int:
        self.post_ok(
            "/inspections",
            {
                "site_id": site_id,
                "inspection_date": "2027-02-01",
                "inspector": "Nadia3680",
                "area": "Area3680",
                "status": "done",
                "notes": "",
            },
        )
        return self.last_id("inspections")

    def obs(self, inspection_id: int, day: str, description: str, photo=False) -> int:
        files = {"photo": ("rail3680.png", PNG)} if photo else None
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": "Nadia3680",
                "location": "Gate3680",
                "severity": "high3680",
                "description": description,
            },
            files=files,
        )
        return self.last_id("observations")

    def action(self, site_id: str, title: str) -> int:
        self.post_ok(
            "/actions/new",
            {
                "title": title,
                "site_id": site_id,
                "owner": "Nadia3680",
                "due_date": "2027-02-20",
            },
        )
        return self.last_id("actions")

    def close_action(self, site_id: str, title: str, evidence: bool) -> None:
        action_id = self.action(site_id, title)
        files = {"evidence": ("proof3680.png", PNG)} if evidence else None
        self.post_ok(
            f"/actions/{action_id}",
            {
                "form": "close",
                "evidence_note": f"{title} done3680",
                "verified_by": "Vera3680",
            },
            files=files,
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/evidence-board?asof={ASOF}")
        for needle in (
            "Evidence board",
            "sites: 4",
            "live observations: 4",
            "with photo: 2",
            "without photo: 2",
            "photo coverage: 50.00%",
            "closed actions: 3",
            "with evidence file: 2",
            "without evidence file: 1",
            "evidence share: 66.67%",
            "withdrawn observations: 1",
            "dated after as-of: 1",
            "100.00%",
            "0.00%",
            "undefined",
            "&lt;b&gt;no photo A3680&lt;/b&gt;",
            "7 days without a photo",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/evidence-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=C3680", text)
        self.post_ok(
            f"/actions/{self.open_action}",
            {
                "form": "close",
                "evidence_note": "Inspect done3680",
                "verified_by": "Vera3680",
            },
            files={"evidence": ("proof3680.png", PNG)},
        )
        moved = self.get_ok(f"/evidence-board?asof={ASOF}")
        self.assertIn("closed actions: 4", moved)
        self.assertIn("with evidence file: 3", moved)
        self.assertIn("evidence share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/evidence-board")
        self.assertIn("no date is assumed", body)
        self.assertIn("photo coverage: undefined", body)
        bad = self.get_ok("/evidence-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live observations:", bad)
        _status, _h, text = self.c.request("GET", "/evidence-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
