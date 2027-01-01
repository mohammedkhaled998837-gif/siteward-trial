"""Host board: a respelled host is one host, counts stand.

Hand calculation first, as of 2027-02-10, today 2027-02-25:
- "Mona 122000": V-122000 visitor at Site A in 2027-02-01, out
  the same day.
- "mona  122000" (the same host respelled): C-122000 contractor
  at Site B in 2027-02-03, still on site, oldest at 7 days.
- Omar122000: C2-122000 contractor at Site A in 2027-02-08, out
  2027-02-09.
Expected: hosts 2 not 3, live entries 3, visitors 1,
contractors 2, departed 2, on site 1, departed share 66.67%.
Mona's one row: 2 live, 1 visitor, 1 contractor, 1 departed,
1 on site, 50.00%, 2 sites, oldest C-122000 at 7 days. CSV is
header + 2 rows, "Mona 122000" once under her first recorded
spelling, live entries summing to 3. Signing C-122000 out on
2027-02-09 on the visitors screen moves the board: departed 3,
on site 0, departed share 100.00%, hosts still 2.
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


class HostBoardRespelledWd122000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A122000", "Site B122000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Host Co122000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        v1 = self.entry(
            "V-122000", "visitor", 1, "2027-02-01", "Mona 122000", "Ana122000"
        )
        self.sign_out(v1, "2027-02-01 16:00")
        self.still = self.entry(
            "C-122000", "contractor", 2, "2027-02-03", "mona  122000", "Ben122000"
        )
        omar = self.entry(
            "C2-122000", "contractor", 1, "2027-02-08", "Omar122000", "Eli122000"
        )
        self.sign_out(omar, "2027-02-09 10:00")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path, fields, files=None):
        status, headers, body = self.c.post(path, fields, files=files)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))
        return headers

    def entry(self, entry_id, kind, site_id, day, host, person) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": kind,
                "company": "GateCo122000",
                "host": host,
                "purpose": "Visit122000",
                "entry_at": f"{day} 09:00",
                "expected_departure": f"{day} 17:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina122000",
                "notes": "",
            },
        )
        return int(
            self.sql(f"SELECT id FROM visitor_entries WHERE entry_id='{entry_id}'")[0][
                0
            ]
        )

    def sign_out(self, pk: int, departed_at: str) -> None:
        self.post_ok(
            f"/visitors/{pk}",
            {"form": "sign_out", "departed_at": departed_at, "actor": "Gate122000"},
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/host-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_host_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "hosts: 2",
            "live entries: 3",
            "visitors: 1",
            "contractors: 2",
            "departed: 2",
            "on site: 1",
            "departed share: 66.67%",
            (
                "2 live · 1 visitors · 1 contractors · 1 departed · "
                "1 on site · 0 withdrawn · 0 after as-of · 2 sites"
            ),
            "50.00%",
            "C-122000 on 2027-02-03, 7 days on site",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 122000"), 1)
        self.assertNotIn("mona  122000", body)
        status, _h, text = self.c.request("GET", f"/host-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 122000"), 1)
        self.sign_out(self.still, "2027-02-09 10:00")
        moved = self.board()
        self.assertIn("hosts: 2", moved)
        self.assertIn("departed: 3", moved)
        self.assertIn("on site: 0", moved)
        self.assertIn("departed share: 100.00%", moved)


if __name__ == "__main__":
    unittest.main()
