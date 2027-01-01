"""Finding closer board: a respelled closer counts once.

Hand calculation first, as of 2027-02-10:
- "Mona 106000" closes FA-106000 (site A, owner "Ana 106000",
  priority "today106000") due 2027-02-03, closed 2027-02-03,
  on time.
- Same closer respelled "mona  106000" closes FB-106000
  (site B, owner "ana  106000", priority "TODAY106000") due
  2027-02-04, closed 2027-02-06, late by 2 days.
- Omar106000 closes FD-106000 due 2027-02-09, closed
  2027-02-09, on time.
Expected: closers 2, live closures 3, on time 2, late 1,
on-time share 66.67%. Mona row under first spelling: 2 live,
1 on time, 1 late, 2 late days, share 50.00%, 2 sites,
1 owner, 1 priority, latest FB-106000 closed 2027-02-06 due
2027-02-04, 4 days before. CSV header + 2 rows, "Mona 106000"
once, live sum 3. Closing FF-106000 (due 2027-02-09) on
2027-02-09 by "MONA 106000" from its screen: live 4, on time
3, share 75.00%, closers still 2, Mona 3 live 2 on time.
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client
from tests.test_plan_board3619 import SITE

ASOF = "2027-02-10"


class FindingCloserRespelledWd106000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A106000", "Site B106000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.walk("SW-A106000", "1", "2027-02-01")
        self.walk("SW-B106000", "2", "2027-02-02")
        self.finding(
            "SW-A106000", "FA-106000", "2027-02-03", "Ana 106000", "today106000"
        )
        self.finding(
            "SW-B106000", "FB-106000", "2027-02-04", "ana  106000", "TODAY106000"
        )
        self.finding(
            "SW-B106000", "FD-106000", "2027-02-09", "OwnerB106000", "week106000"
        )
        self.finding(
            "SW-A106000", "FF-106000", "2027-02-09", "Ana 106000", "today106000"
        )
        self.close("FA-106000", "2027-02-03", "Mona 106000")
        self.close("FB-106000", "2027-02-06", "mona  106000")
        self.close("FD-106000", "2027-02-09", "Omar106000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def walk(self, walk_id: str, site_id: str, walk_date: str) -> None:
        self.post_ok(
            "/safety-walk",
            {
                "walk_id": walk_id,
                "site_id": site_id,
                "walk_date": walk_date,
                "walked_by": "Manager106000",
                "area": "Whole site106000",
                "notes": "",
            },
        )

    def pks(self, finding_id: str) -> tuple[int, int]:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT walk_id, id FROM safety_findings WHERE finding_id=?",
            (finding_id,),
        ).fetchone()
        conn.close()
        assert row is not None, finding_id
        return int(row[0]), int(row[1])

    def finding(
        self, walk_id: str, finding_id: str, due: str, owner: str, priority: str
    ) -> None:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM safety_walks WHERE walk_id=?", (walk_id,)
        ).fetchone()
        conn.close()
        assert row is not None, walk_id
        self.post_ok(
            f"/safety-walk/{row[0]}",
            {
                "form": "add_finding",
                "finding_id": finding_id,
                "location": f"Loc {finding_id}",
                "description": f"Desc {finding_id}",
                "priority": priority,
                "owner": owner,
                "action_agreed": f"Fix {finding_id}",
                "due_date": due,
            },
        )

    def close(self, finding_id: str, closed: str, by: str) -> None:
        walk_pk, finding_pk = self.pks(finding_id)
        self.post_ok(
            f"/safety-walk/{walk_pk}/finding/{finding_pk}",
            {
                "form": "close",
                "closed_by": by,
                "closed_date": closed,
                "evidence": f"Done {finding_id}",
            },
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/finding-closer-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_closer_counts_once(self) -> None:
        body = self.board()
        for needle in (
            "closers: 2",
            "live closures: 3",
            "on time: 2",
            "late: 1",
            "on-time share: 66.67%",
            (
                "2 live · 1 on time · 1 late · 2 late days · 0 withdrawn"
                " · 0 after as-of · 2 sites · 1 owners · 1 priorities"
            ),
            "50.00%",
            "FB-106000 closed 2027-02-06 due 2027-02-04, 4 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 106000"), 1)

        status, _h, text = self.c.request(
            "GET", f"/finding-closer-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(str(text))))
        self.assertEqual(len(rows), 3)
        self.assertEqual([row[1] for row in rows[1:]].count("Mona 106000"), 1)
        live_idx = rows[0].index("live_closures")
        self.assertEqual(sum(int(row[live_idx]) for row in rows[1:]), 3)

        self.close("FF-106000", "2027-02-09", "MONA 106000")
        body = self.board()
        for needle in (
            "closers: 2",
            "live closures: 4",
            "on time: 3",
            "on-time share: 75.00%",
            "3 live · 2 on time · 1 late",
        ):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
