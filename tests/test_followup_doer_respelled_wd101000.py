"""Follow-up doer board: a respelled doer is one doer.

Hand calculation first, as of 2027-02-10 (today 2027-02-25):
- FU-101000A incident 1 site A101000, owner "Ana 101000", due
  2027-02-01, done 2027-02-01 by "Mona 101000": on time.
- FU-101000B incident 2 site B101000, owner "ana  101000" (same
  owner respelled), due 2027-02-03, done 2027-02-05 by
  "mona  101000" (same doer respelled): late 2 days.
- FU-101000C incident 2, owner Omar101000, due 2027-02-08, done
  2027-02-08 by Omar101000: on time.
Board: doers 2, live done 3, on time 2, late 1, share 66.67%.
Mona row (first spelling stands): 2 live, 1 on time, 1 late,
2 late days, 2 sites, 2 incidents, 1 owner, 50.00%, latest
FU-101000B done 2027-02-05, 5 days before. CSV header + 2 rows,
"Mona 101000" once, live column sums 3. Completing FU-101000D
(due 2027-02-09) on 2027-02-09 by "MONA 101000" from its screen:
live 4, on time 3, share 75.00%, doers still 2.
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


class FollowupDoerRespelledWd101000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 25)))
        for name in ("Site A101000", "Site B101000"):
            self.post_ok("/sites", {"name": name, **SITE})
        conn = sqlite3.connect(self.db)
        for site_id, when, case in (
            (1, "2027-01-20", "C-A101000"),
            (2, "2027-01-18", "C-B101000"),
        ):
            conn.execute(
                "INSERT INTO incidents(employee_name, site_id,"
                " incident_date, description, case_number, privacy_case)"
                " VALUES(?,?,?,?,?,?)",
                ("Worker101000", site_id, when, "Hurt101000", case, 1),
            )
        conn.commit()
        conn.close()
        self.item(
            "FU-101000A", "1", "Ana 101000", "2027-02-01", "2027-02-01", "Mona 101000"
        )
        self.item(
            "FU-101000B",
            "2",
            "ana  101000",
            "2027-02-03",
            "2027-02-05",
            "mona  101000",
        )
        self.item(
            "FU-101000C", "2", "Omar101000", "2027-02-08", "2027-02-08", "Omar101000"
        )
        self.item("FU-101000D", "1", "Ana 101000", "2027-02-09", "", "")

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
                "evidence_note": "Evidence101000" if done else "",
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

    def test_respelled_doer_counts_once(self) -> None:
        body = self.get_ok(f"/followup-doer-board?asof={ASOF}")
        for needle in (
            "doers: 2",
            "live done: 3",
            "on time: 2",
            "late: 1",
            "on-time share: 66.67%",
            "Mona 101000",
            "2 live done · 1 on time · 1 late · 2 late days",
            "2 sites · 2 incidents · 1 owners",
            "50.00%",
            "FU-101000B done 2027-02-05 due 2027-02-03, 5 days before",
        ):
            self.assertIn(needle, body)
        self.assertEqual(body.count("Mona 101000"), 1)
        status, _h, text = self.c.request(
            "GET", f"/followup-doer-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(text.count("Mona 101000"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        self.post_ok(
            f"/incident-followups/{self.pk('FU-101000D')}",
            {
                "form": "complete",
                "done_date": "2027-02-09",
                "done_by": "MONA 101000",
                "evidence_note": "Evidence101000",
            },
        )
        body = self.get_ok(f"/followup-doer-board?asof={ASOF}")
        for needle in ("doers: 2", "live done: 4", "on time: 3", "75.00%"):
            self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
