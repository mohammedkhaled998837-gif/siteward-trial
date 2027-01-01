"""Departure recorder board counts a respelled recorder once.

Hand calculation first (today 2027-02-25, board as of 2027-02-10):
VA73000 site A host "Host 73000" person "Ana 73000" expected
2027-02-03 17:00 out 16:00 by "Mona 73000" (on/before); VB73000
site B host "host  73000" person "ana  73000" (same host and
person respelled) expected 2027-02-06 17:00 out 18:30 by
"mona  73000" (same recorder respelled, after expected); VD73000
site B expected 2027-02-09 17:00 out 17:00 by "Omar 73000"
(on/before). Expected: recorders 2, live 3, on/before 2, after
expected 1, share 66.67%; Mona 2 live, 1 on/before, 1 after,
50.00%, 2 sites, 1 host, 1 person, latest VB73000 departed
2027-02-06 expected 2027-02-06 17:00, 4 days before; Omar 1 live
at 100.00%. CSV header + 2 rows, Mona once, live column sums 3.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_equipment_board3595 import SITE
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class DepartureRecorderRespelledWd73000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A73000", "Site B73000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.sign_out(
            self.entry("VA73000", 1, "2027-02-03", "Host 73000", "Ana 73000"),
            "2027-02-03 16:00",
            "Mona 73000",
        )
        self.sign_out(
            self.entry("VB73000", 2, "2027-02-06", "host  73000", "ana  73000"),
            "2027-02-06 18:30",
            "mona  73000",
        )
        self.sign_out(
            self.entry("VD73000", 2, "2027-02-09", "Host 73000", "Dee 73000"),
            "2027-02-09 17:00",
            "Omar 73000",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def entry(
        self, entry_id: str, site_id: int, day: str, host: str, person: str
    ) -> int:
        self.post_ok(
            "/visitors",
            {
                "entry_id": entry_id,
                "site_id": str(site_id),
                "person_name": person,
                "kind": "visitor",
                "company": "GateCo73000",
                "host": host,
                "purpose": "Visit73000",
                "entry_at": f"{day} 09:00",
                "expected_departure": f"{day} 17:00",
                "induction_confirmed": "yes",
                "induction_by": "Dina73000",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = int(
            conn.execute(
                "SELECT id FROM visitor_entries WHERE entry_id=?", (entry_id,)
            ).fetchone()[0]
        )
        conn.close()
        return pk

    def sign_out(self, pk: int, departed_at: str, actor: str) -> None:
        self.post_ok(
            f"/visitors/{pk}",
            {"form": "sign_out", "departed_at": departed_at, "actor": actor},
        )

    def test_respelled_recorder_counts_once(self) -> None:
        status, _h, body = self.c.request(
            "GET", f"/departure-recorder-board?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        for needle in (
            "recorders: 2",
            "live departures: 3",
            "on/before expected: 2",
            "after expected: 1",
            "on-time share: 66.67%",
            (
                "2 live · 1 on/before expected · 1 after expected"
                " · 0 withdrawn · 0 after as-of · 2 sites · 1 hosts"
                " · 1 people"
            ),
            "50.00%",
            "VB73000 departed 2027-02-06 expected 2027-02-06 17:00, 4 days before",
            "100.00%",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 73000"), 1)

        status, _h, text = self.c.request(
            "GET", f"/departure-recorder-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(row[2]) for row in rows[1:]), 3)
        mona = [row for row in rows[1:] if row[1] == "Mona 73000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0][2:5], ["2", "1", "1"])
        self.assertEqual(mona[0][8:11], ["2", "1", "1"])


if __name__ == "__main__":
    unittest.main()
