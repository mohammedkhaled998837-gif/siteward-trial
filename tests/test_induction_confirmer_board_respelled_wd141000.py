"""Induction confirmer board counts a respelled confirmer once.

Hand calculation first, as of 2027-02-10 (today 2027-02-25):
"Mona 141000" confirmed VA-141000 at Alpha141000, host
"Host 141000", person Ana 141000, entered 2027-02-03, out that
day. "mona  141000" (the same confirmer respelled) confirmed
VB-141000 at Beta141000, host "host  141000" (the same host),
person "ana  141000" (the same person), entered 2027-02-06,
still on site. Omar141000 confirmed VC-141000 at Beta141000,
entered and out 2027-02-09. Expected: confirmers 2 not 3, live
3, departed 2, still on site 1, departed share 66.67%; the Mona
row live 2, departed 1, still 1, share 50.00%, sites 2, hosts 1,
people 1, latest VB-141000 entered 2027-02-06, 4 days before.
CSV header + 2 rows, live sum 3, "Mona 141000" once. Signing
VB-141000 out from its screen: departed 3, still 0, share
100.00%, confirmers stay 2.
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


class InductionConfirmerRespelledWd141000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Alpha141000", "Beta141000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.sign_out(
            self.entry(
                "VA-141000",
                1,
                "2027-02-03",
                "Host 141000",
                "Ana 141000",
                "Mona 141000",
            ),
            "2027-02-03 16:00",
        )
        self.still = self.entry(
            "VB-141000",
            2,
            "2027-02-06",
            "host  141000",
            "ana  141000",
            "mona  141000",
        )
        self.sign_out(
            self.entry(
                "VC-141000",
                2,
                "2027-02-09",
                "HostB141000",
                "Dee141000",
                "Omar141000",
            ),
            "2027-02-09 17:00",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def entry(
        self,
        entry_id: str,
        site_id: int,
        day: str,
        host: str,
        person: str,
        confirmer: str,
    ) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": "visitor",
                "company": "GateCo141000",
                "host": host,
                "purpose": "Visit141000",
                "entry_at": f"{day} 09:00",
                "expected_departure": f"{day} 17:00",
                "induction_confirmed": "yes",
                "induction_by": confirmer,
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
            {"form": "sign_out", "departed_at": departed_at, "actor": "Gate141000"},
        )

    def board(self) -> str:
        status, _h, body = self.c.request(
            "GET", f"/induction-confirmer-board?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_confirmer_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "confirmers: 2",
            "live entries: 3",
            "departed: 2",
            "still on site: 1",
            "departed share: 66.67%",
            (
                "2 live · 1 departed · 1 still on site"
                " · 0 withdrawn · 0 after as-of · 2 sites · 1 hosts"
                " · 1 people"
            ),
            "50.00%",
            "VB-141000 entered 2027-02-06, 4 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 141000"), 1)

        status, _h, text = self.c.request(
            "GET", f"/induction-confirmer-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 3)
        live_col = rows[0].index("live_entries")
        self.assertEqual(sum(int(row[live_col]) for row in rows[1:]), 3)
        self.assertEqual(str(text).count("Mona 141000"), 1)

        self.sign_out(self.still, "2027-02-09 16:00")
        body = self.board()
        for needle in (
            "confirmers: 2",
            "departed: 3",
            "still on site: 0",
            "departed share: 100.00%",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
