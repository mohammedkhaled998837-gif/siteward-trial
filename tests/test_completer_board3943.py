"""Completer board: plan occurrences per completer as recorded.

Hand calculation first (README, Inspection plan: 1926.20(b)(2)
frequent and regular inspections by competent persons; the
entered plan items set what is owed, no completion quota or
on-time target assumed), as of 2027-02-10:
- =Mona3943 <b>lead</b>: PA-3943 site A due 2027-02-01 done
  2027-02-01 on time; PB-3943 site B due 2027-02-03 done
  2027-02-05 late by 2 days; PC-3943 site A due 2027-02-08
  done 2027-02-15, after as-of. Live 2, on time 1, late 1,
  share 50.00%, sites 2, areas 2, latest PB-3943 done
  2027-02-05, 5 days before, late days 2.
- Omar3943: PD-3943 site B due 2027-02-08 done 2027-02-08.
  Live 1, share 100.00%, latest 2 days before.
- Sara3943: PE-3943 site A due 2027-02-20 done 2027-02-20
  only, after. Live 0, share undefined, no live completion.
Totals: completers 3, live completions 3, on time 2, late 1,
after as-of 2, on-time share 66.67%. CSV header + 3 rows,
asof in every row, formula name escaped. Completing PF-3943
(site A due 2027-02-09) on 2027-02-09 by Sara3943 from its
screen moves the board: live 4, on time 3, share 75.00%.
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
MONA = "=Mona3943 <b>lead</b>"


class CompleterBoard3943Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3943", "Site B3943"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.item("1", "PA-3943", "Yard3943", "2027-02-01")
        self.item("2", "PB-3943", "Roof3943", "2027-02-03")
        self.item("1", "PC-3943", "Yard3943", "2027-02-08")
        self.item("2", "PD-3943", "Roof3943", "2027-02-08")
        self.item("1", "PE-3943", "Yard3943", "2027-02-20")
        self.item("1", "PF-3943", "Gate3943", "2027-02-09")
        self.post_ok("/plan/generate", {"month": "2027-02"})
        self.complete("PA-3943", "2027-02-01", "2027-02-01", MONA)
        self.complete("PB-3943", "2027-02-03", "2027-02-05", MONA)
        self.complete("PC-3943", "2027-02-08", "2027-02-15", MONA)
        self.complete("PD-3943", "2027-02-08", "2027-02-08", "Omar3943")
        self.complete("PE-3943", "2027-02-20", "2027-02-20", "Sara3943")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def item(self, site_id: str, title: str, area: str, anchor: str) -> None:
        self.post_ok(
            "/plan/items",
            {
                "site_id": site_id,
                "area": area,
                "title": title,
                "item_type": "general",
                "basis": "owner",
                "frequency_kind": "monthly",
                "weekday": "",
                "interval_days": "",
                "anchor_date": anchor,
                "shifts_per_day": "1",
                "calendar": "working",
                "owner": "Owner3943",
                "competence_recorded": "yes",
                "active_from": "2027-02-01",
                "active_to": "2027-02-28",
                "plan_version": "1",
                "shift_duty_cover": "",
            },
        )

    def occ(self, title: str, due: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT o.id FROM plan_occurrences o JOIN plan_items i "
            "ON i.id=o.item_id WHERE i.title=? AND o.due_date=?",
            (title, due),
        ).fetchone()
        conn.close()
        assert row is not None, (title, due)
        return int(row[0])

    def complete(self, title: str, due: str, done: str, by: str) -> None:
        self.post_ok(
            f"/plan/occurrences/{self.occ(title, due)}/complete",
            {"completed_date": done, "completed_by": by},
        )

    def board(self, query: str = f"?asof={ASOF}") -> str:
        status, _h, body = self.c.request("GET", f"/completer-board{query}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.board()
        for needle in (
            "Completer board",
            "completers: 3",
            "live completions: 3",
            "on time: 2",
            "late: 1",
            "after as-of: 2",
            "on-time share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "&lt;b&gt;lead&lt;/b&gt;",
            "PB-3943",
            "5 days",
            "no live completion by then",
            "/completer-board.csv?asof=2027-02-10",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request("GET", f"/completer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3943", text)
        self.complete("PF-3943", "2027-02-09", "2027-02-09", "Sara3943")
        moved = self.board()
        self.assertIn("live completions: 4", moved)
        self.assertIn("on time: 3", moved)
        self.assertIn("on-time share: 75.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.board("")
        self.assertIn("no date is assumed", body)
        self.assertIn("on-time share: undefined", body)
        bad = self.board("?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live completions:", bad)
        _status, _h, text = self.c.request("GET", "/completer-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
