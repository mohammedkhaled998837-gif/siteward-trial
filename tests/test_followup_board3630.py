"""Follow-up board: incident follow-ups per site at an entered date.

Hand calculation first (OSHA incident-investigation guidance; no
federal deadline, due dates entered by the manager), as of
2027-02-10:
- Site A3630: FU-A1 due 2027-02-01 open, 9 days overdue; FU-A2
  due 2027-02-10 due today; FU-A3 due 2027-02-05 done
  2027-02-03; FU-A4 due 2027-02-20 done 2027-02-15, after the
  as-of date, so it reads open upcoming then; one withdrawn
  apart. Live 4, open 3, done 1, done share 25.00%.
- Site B3630: FU-B1 due 2027-02-15 open upcoming; FU-B2 due
  2027-01-25 done 2027-01-20. Live 2, open 1, done 1, 50.00%.
- Site C3630: only an incident dated 2027-02-15, after as-of;
  its item enters no count. Live 0, share undefined.
- Site =D3630: FU-D1 due 2027-02-01 done 2027-01-30. Live 1,
  done 1, share 100.00%.
Totals: sites 4, with live follow-ups 3, without 1, live 7,
open 4, overdue 1, due today 1, upcoming 2, done 3, done share
42.86%, withdrawn 1, incident after as-of 1. Oldest overdue
FU-A1, 9 days. CSV header + 4 rows, asof every row, formula
site escaped, privacy case never named.
Completing FU-A1 on the follow-up screen (done 2027-02-10 with
evidence) moves the board: open 3, overdue 0, done 4, 57.14%.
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


class FollowupBoard3630Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 15)))
        for name in ("Site A3630", "Site B3630", "Site C3630", "=D3630"):
            self.post_ok("/sites", {"name": name, **SITE})
        conn = sqlite3.connect(self.db)
        for site_id, when, case in (
            (1, "2027-01-20", "C-A3630"),
            (2, "2027-01-18", "C-B3630"),
            (3, "2027-02-15", "C-C3630"),
            (4, "2027-01-22", "C-D3630"),
        ):
            conn.execute(
                "INSERT INTO incidents(employee_name, site_id,"
                " incident_date, description, case_number, privacy_case)"
                " VALUES(?,?,?,?,?,?)",
                ("<Worker3630>", site_id, when, "Hurt3630", case, 1),
            )
        conn.commit()
        conn.close()
        self.item("FU-A1", "1", "2027-02-01")
        self.item("FU-A2", "1", "2027-02-10")
        self.item("FU-A3", "1", "2027-02-05", "2027-02-03")
        self.item("FU-A4", "1", "2027-02-20", "2027-02-15")
        self.item("FU-AW", "1", "2027-02-03")
        self.post_ok(
            f"/incident-followups/{self.pk('FU-AW')}",
            {
                "form": "withdraw",
                "reason": "Duplicate3630",
                "actor": "Nadia3630",
                "event_date": "2027-02-04",
            },
        )
        self.item("FU-B1", "2", "2027-02-15")
        self.item("FU-B2", "2", "2027-01-25", "2027-01-20")
        self.item("FU-C1", "3", "2027-02-20")
        self.item("FU-D1", "4", "2027-02-01", "2027-01-30")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return str(body)

    def item(
        self, followup_id: str, incident_id: str, due: str, done: str = ""
    ) -> None:
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": followup_id,
                "incident_id": incident_id,
                "item": f"Item {followup_id}",
                "owner": "Owner3630",
                "due_date": due,
                "status": "done" if done else "open",
                "done_date": done,
                "done_by": "Owner3630" if done else "",
                "evidence_note": "Evidence3630" if done else "",
                "notes": "",
            },
        )

    def pk(self, followup_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM incident_followups WHERE followup_id=?", (followup_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/followup-board?asof={ASOF}")
        for needle in (
            "Follow-up board",
            "sites: 4",
            "with live follow-ups: 3",
            "without live follow-ups: 1",
            "live: 7",
            "open: 4",
            "overdue: 1",
            "due today: 1",
            "upcoming: 2",
            "done: 3",
            "done share: 42.86%",
            "withdrawn: 1",
            "incident after as-of: 1",
            "FU-A1",
            "9 days overdue",
            "25.00%",
            "50.00%",
            "100.00%",
            "undefined",
            "no live follow-ups",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Worker3630", body)
        self.assertNotIn("C-A3630", body)
        status, _h, text = self.c.request("GET", f"/followup-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 5)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=D3630", text)
        self.assertNotIn("Worker3630", text)
        self.post_ok(
            f"/incident-followups/{self.pk('FU-A1')}",
            {
                "form": "complete",
                "done_date": "2027-02-10",
                "done_by": "Owner3630",
                "evidence_note": "Statements signed3630",
            },
        )
        moved = self.get_ok(f"/followup-board?asof={ASOF}")
        for needle in ("open: 3", "overdue: 0", "done: 4", "done share: 57.14%"):
            self.assertIn(needle, moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/followup-board")
        self.assertIn("live: 8", body)
        self.assertIn("undefined", body)
        bad = self.get_ok("/followup-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("done share:", bad)
        refused = self.get_ok("/followup-board.csv")
        self.assertIn("asof is empty", refused)
