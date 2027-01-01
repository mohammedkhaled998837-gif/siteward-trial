"""Location board: a respelled location counts once.

Hand calculation first, as of 2027-02-10: "Gate 155000" open
2027-01-20 site A observer "Mona 155000" severity "High 155000"
Rail155000 (21 days); same place "gate  155000" closed 2027-02-01
site B observer "mona  155000" severity "high  155000";
Yard155000 open 2027-02-08 site A Omar155000 low155000.
Locations 2 not 3, live 3, open 2, closed 1, share 33.33%.
Gate live 2 open 1 closed 1 50.00% sites 2 observers 1
severities 1, oldest Rail155000 21 days, latest 2027-02-01
9 days before. CSV header + 2 rows, live sum 3, "Gate 155000"
once. Recording "GATE 155000" closed 2027-02-09: live 4,
open 2, closed 2, 50.00%, locations 2, Gate 66.67%.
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


class LocationBoardRespelledWd155000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A155000", "Site B155000"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.round("1", "2027-01-20")
        b = self.round("2", "2027-02-01")
        self.obs(
            a, "2027-01-20", "Gate 155000", "Mona 155000", "High 155000", "Rail155000"
        )
        closed = self.obs(
            b,
            "2027-02-01",
            "gate  155000",
            "mona  155000",
            "high  155000",
            "closed gate155000",
        )
        self.post_ok(f"/observations/{closed}/close", {"closure_note": "Fixed155000"})
        self.obs(
            a, "2027-02-08", "Yard155000", "Omar155000", "low155000", "open yard155000"
        )
        self.round_b = b

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def round(self, site_id: str, day: str) -> int:
        self.post_ok(
            "/inspections",
            {
                "site_id": site_id,
                "inspection_date": day,
                "inspector": "Nadia155000",
                "area": "Area155000",
                "status": "done",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute("SELECT MAX(id) FROM inspections").fetchone()
        conn.close()
        return int(row[0])

    def obs(
        self,
        inspection_id: int,
        day: str,
        location: str,
        observer: str,
        severity: str,
        desc: str,
    ) -> int:
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": observer,
                "location": location,
                "severity": severity,
                "description": desc,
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

    def test_respelled_location_counts_once(self) -> None:
        body = self.get_ok(f"/location-board?asof={ASOF}")
        for needle in (
            "locations: 2",
            "live: 3",
            "open: 2",
            "closed: 1",
            "closed share: 33.33%",
            "2 live · 1 open · 1 closed · 2 sites · 1 observers · 1 severities",
            "50.00%",
            "Rail155000",
            "21 days",
            "9 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Gate 155000"), 1)
        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/location-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        by_loc = {r[1]: r for r in rows[1:]}
        self.assertEqual(
            by_loc["Gate 155000"][2:9], ["2", "1", "1", "50.00%", "2", "1", "1"]
        )
        # Recording the same place respelled again moves one row.
        extra = self.obs(
            self.round_b,
            "2027-02-09",
            "GATE 155000",
            "MONA 155000",
            "HIGH 155000",
            "again155000",
        )
        self.post_ok(f"/observations/{extra}/close", {"closure_note": "Fixed155000"})
        body = self.get_ok(f"/location-board?asof={ASOF}")
        for needle in (
            "locations: 2",
            "live: 4",
            "open: 2",
            "closed: 2",
            "closed share: 50.00%",
            "66.67%",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
