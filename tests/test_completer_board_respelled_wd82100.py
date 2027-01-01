"""Completer board: a respelled completer is one row, counts stand.

Hand calculation first, as of 2027-02-10:
- "Mona 82100": PA-82100 site A area Yard82100 due 2027-02-01
  done 2027-02-01 on time. Same completer respelled
  "mona  82100": PB-82100 site B area "yard82100" due 2027-02-03
  done 2027-02-05 late by 2 days. One row: live 2, on time 1,
  late 1, late days 2, share 50.00%, sites 2, areas 1, latest
  PB-82100 done 2027-02-05, 5 days before.
- Omar82100: PD-82100 due 2027-02-08 done 2027-02-08, live 1,
  share 100.00%.
Totals: completers 2, live 3, on time 2, late 1, share 66.67%.
CSV header + 2 rows, "Mona 82100" once. Completing PF-82100
(due 2027-02-09) on 2027-02-09 by "MONA 82100" from its screen:
live 4, on time 3, share 75.00%, completers still 2.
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


class CompleterBoardRespelledWd82100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A82100", "Site B82100"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.item("1", "PA-82100", "Yard82100", "2027-02-01")
        self.item("2", "PB-82100", "yard82100", "2027-02-03")
        self.item("2", "PD-82100", "Roof82100", "2027-02-08")
        self.item("1", "PF-82100", "Gate82100", "2027-02-09")
        self.post_ok("/plan/generate", {"month": "2027-02"})
        self.complete("PA-82100", "2027-02-01", "2027-02-01", "Mona 82100")
        self.complete("PB-82100", "2027-02-03", "2027-02-05", "mona  82100")
        self.complete("PD-82100", "2027-02-08", "2027-02-08", "Omar82100")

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
                "owner": "Owner82100",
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

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/completer-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), (status, body[-300:]))
        return str(body)

    def test_respelled_completer_is_one_row(self) -> None:
        body = self.board()
        for needle in (
            "completers: 2",
            "live completions: 3",
            "on time: 2",
            "late: 1",
            "on-time share: 66.67%",
            "2 live · 1 on time · 1 late · 2 late days",
            "2 sites · 1 areas",
            "50.00%",
            "100.00%",
            "PB-82100",
            "5 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 82100"), 1)
        self.assertNotIn("mona  82100", body)
        status, _h, text = self.c.request("GET", f"/completer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 82100"), 1)
        self.complete("PF-82100", "2027-02-09", "2027-02-09", "MONA 82100")
        moved = self.board()
        for needle in (
            "completers: 2",
            "live completions: 4",
            "on time: 3",
            "on-time share: 75.00%",
            "3 live · 2 on time · 1 late",
        ):
            self.assertIn(needle, moved)
