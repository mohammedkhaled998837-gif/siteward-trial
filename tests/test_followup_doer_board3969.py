"""Follow-up doer board: incident follow-ups per doer as recorded.

Hand calculation first (README, Incident follow-ups: OSHA
incident-investigation guidance sets no federal follow-up
deadline, due dates are entered, no doer quota or on-time
target assumed), as of 2027-02-10:
- =Mona3969 <b>lead</b>: FU-M1 incident 1 site A due 2027-02-01
  done 2027-02-01 on time; FU-M2 incident 2 site B due
  2027-02-03 done 2027-02-05 late by 2 days; FU-M3 due
  2027-02-08 done 2027-02-15, after as-of. Live 2, on time 1,
  late 1, share 50.00%, sites 2, incidents 2, owners 2, late
  days 2, latest FU-M2 done 2027-02-05, 5 days before.
- Omar3969: FU-O1 due 2027-02-08 done 2027-02-08. Live 1,
  share 100.00%, latest 2 days before.
- Sara3969: FU-S1 due 2027-02-20 done 2027-02-20 only after;
  FU-S2 due 2027-02-02 done 2027-02-02 then withdrawn. Live 0,
  share undefined, withdrawn 1, no live done item.
Totals: doers 3, live done 3, on time 2, late 1, after as-of
2, withdrawn 1, on-time share 66.67%. CSV header + 3 rows,
asof in every row, formula name escaped, privacy case never
named. Completing FU-X1 (due 2027-02-09) on 2027-02-09 by
Sara3969 from its screen moves the board: live 4, on time 3,
share 75.00%.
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
MONA = "=Mona3969 <b>lead</b>"


class FollowupDoerBoard3969Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A3969", "Site B3969"):
            self.post_ok("/sites", {"name": name, **SITE})
        conn = sqlite3.connect(self.db)
        for site_id, when, case in (
            (1, "2027-01-20", "C-A3969"),
            (2, "2027-01-18", "C-B3969"),
        ):
            conn.execute(
                "INSERT INTO incidents(employee_name, site_id,"
                " incident_date, description, case_number, privacy_case)"
                " VALUES(?,?,?,?,?,?)",
                ("<Worker3969>", site_id, when, "Hurt3969", case, 1),
            )
        conn.commit()
        conn.close()
        self.item("FU-M1", "1", "OwnerA3969", "2027-02-01", "2027-02-01", MONA)
        self.item("FU-M2", "2", "OwnerB3969", "2027-02-03", "2027-02-05", MONA)
        self.item("FU-M3", "1", "OwnerA3969", "2027-02-08", "2027-02-15", MONA)
        self.item("FU-O1", "2", "OwnerB3969", "2027-02-08", "2027-02-08", "Omar3969")
        self.item("FU-S1", "1", "OwnerA3969", "2027-02-20", "2027-02-20", "Sara3969")
        self.item("FU-S2", "1", "OwnerA3969", "2027-02-02", "2027-02-02", "Sara3969")
        self.post_ok(
            f"/incident-followups/{self.pk('FU-S2')}",
            {
                "form": "withdraw",
                "reason": "Duplicate3969",
                "actor": "Nadia3969",
                "event_date": "2027-02-04",
            },
        )
        self.item("FU-X1", "1", "OwnerA3969", "2027-02-09", "", "")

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
        self,
        followup_id: str,
        incident_id: str,
        owner: str,
        due: str,
        done: str,
        done_by: str,
    ) -> None:
        self.post_ok(
            "/incident-followups",
            {
                "followup_id": followup_id,
                "incident_id": incident_id,
                "item": f"Item {followup_id}",
                "owner": owner,
                "due_date": due,
                "status": "done" if done else "open",
                "done_date": done,
                "done_by": done_by,
                "evidence_note": "Evidence3969" if done else "",
                "notes": "",
            },
        )

    def pk(self, followup_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM incident_followups WHERE followup_id=?",
            (followup_id,),
        ).fetchone()
        conn.close()
        return int(row[0])

    def test_board_hand_calc_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/followup-doer-board?asof={ASOF}")
        for needle in (
            "Follow-up doer board",
            "doers: 3",
            "live done: 3",
            "on time: 2",
            "late: 1",
            "after as-of: 2",
            "withdrawn: 1",
            "on-time share: 66.67%",
            "50.00%",
            "100.00%",
            "undefined",
            "FU-M2",
            "5 days before",
            "no live done item",
            "&lt;b&gt;lead&lt;/b&gt;",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("Worker3969", body)
        self.assertNotIn("C-A3969", body)
        status, _h, text = self.c.request(
            "GET", f"/followup-doer-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Mona3969", text)
        self.assertNotIn("Worker3969", text)
        self.post_ok(
            f"/incident-followups/{self.pk('FU-X1')}",
            {
                "form": "complete",
                "done_date": "2027-02-09",
                "done_by": "Sara3969",
                "evidence_note": "Statements signed3969",
            },
        )
        moved = self.get_ok(f"/followup-doer-board?asof={ASOF}")
        for needle in ("live done: 4", "on time: 3", "on-time share: 75.00%"):
            self.assertIn(needle, moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/followup-doer-board")
        self.assertIn("live done: 5", body)
        self.assertIn("undefined", body)
        bad = self.get_ok("/followup-doer-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("on-time share:", bad)
        refused = self.get_ok("/followup-doer-board.csv")
        self.assertIn("asof is empty", refused)
