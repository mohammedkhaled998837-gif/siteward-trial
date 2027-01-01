"""Verifier board: a respelled verifier is one row.

Hand calculation first, as of 2027-02-10 (sheet wd90000):
"Mona 90000" verified Guard90000 on time; "mona  90000"
(lowercase, double space) verified Rail90000 late, owner
"ana  90000" respelling "Ana 90000". One row: verified 2,
on time 1, late 1, share 50.00%, sites 2, owners 1, latest
Rail90000 2027-02-06, 4 days before. Omar90000 verified
Sign90000 on time. Totals: verifiers 2, verified 3, on
time 2, late 1, share 66.67%. CSV header + 2 rows, "Mona
90000" once. Closing Gate90000 verified by "MONA 90000":
verified 4, on time 3, share 75.00%, verifiers still 2.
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


class VerifierBoardRespelledWd90000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = [date(2027, 1, 20)]
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today[0]))
        for name in ("Site A90000", "Site B90000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Verifier Co90000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.close(
            "Guard90000", 1, "Ana 90000", "2027-02-05", "2027-02-03", "Mona 90000"
        )
        self.close(
            "Rail90000", 2, "ana  90000", "2027-02-01", "2027-02-06", "mona  90000"
        )
        self.close("Sign90000", 1, "Ben90000", "2027-02-09", "2027-02-09", "Omar90000")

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

    def close(self, title, site_id, owner, due, closed, verifier) -> int:
        self.today[0] = date(2027, 1, 20)
        self.post_ok(
            "/actions/new",
            {"title": title, "site_id": str(site_id), "owner": owner, "due_date": due},
        )
        pk = int(self.sql("SELECT MAX(id) FROM actions")[0][0])
        self.today[0] = date.fromisoformat(closed)
        self.post_ok(
            f"/actions/{pk}",
            {
                "form": "close",
                "evidence_note": f"{title} evidence90000",
                "verified_by": verifier,
            },
        )
        return pk

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/verifier-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_verifier_one_row(self) -> None:
        body = self.board()
        for needle in (
            "verifiers: 2",
            "verified closures: 3",
            "on time: 2",
            "late: 1",
            "on-time share: 66.67%",
            (
                "2 verified · 1 on time · 1 late · 0 withdrawn · "
                "0 after as-of · 2 sites · 1 owners"
            ),
            "50.00%",
            "Rail90000 on 2027-02-06, 4 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 90000"), 1)
        status, _h, text = self.c.request("GET", f"/verifier-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 90000"), 1)
        mona = next(r for r in rows[1:] if r[1] == "Mona 90000")
        self.assertEqual(mona[2:10], ["2", "1", "1", "0", "0", "50.00%", "2", "1"])
        self.close("Gate90000", 2, "Ben90000", "2027-02-09", "2027-02-09", "MONA 90000")
        moved = self.board()
        self.assertIn("verifiers: 2", moved)
        self.assertIn("verified closures: 4", moved)
        self.assertIn("on time: 3", moved)
        self.assertIn("on-time share: 75.00%", moved)


if __name__ == "__main__":
    unittest.main()
