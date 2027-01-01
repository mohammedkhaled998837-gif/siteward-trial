"""Committee decisions board: decisions owed per owner at a date.

Hand calculation first (README, Safety committee meetings:
decisions each with an owner and a due date, a decision
converts into exactly one corrective action, past-due open or
never-converted is overdue; OSHA worker-participation guidance
sets no cadence or closure quota), as of 2027-02-10:
- Meeting SC-3722A (site A, 2027-01-15, live). Owner
  =Sara3722: "Fix <guard>3722" due 2027-01-20 converted and
  its action closed; "Brief crew3722" due 2027-01-25 never
  converted, open and 16 days past due; "Audit store3722"
  due 2027-03-01 converted, open, not overdue. Decisions 3,
  converted 2, never converted 1, closed 1, open 2, overdue
  1, closed share 33.33%, oldest open Brief crew3722.
  Owner Omar3722: "Guard press3722" due 2027-02-01 converted
  and closed; "Tag ladder3722" due 2027-02-05 converted,
  open, 5 days past due. Decisions 2, converted 2, never 0,
  closed 1, open 1, overdue 1, closed share 50.00%.
- Meeting SC-3722B (2027-02-20, after as-of): one Sara
  decision, apart. Meeting SC-3722C (2027-01-20, withdrawn):
  one Omar decision, apart.
Totals: owners 2, decisions 5, converted 4, never converted
1, closed 2, open 3, overdue 2, closed share 40.00%,
withdrawn-meeting decisions 1, after as-of 1. CSV header + 2
rows, asof in every row, formula owner escaped. Closing the
Tag ladder action on the action screen moves the board:
closed 3, open 2, overdue 1, closed share 60.00%.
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


class CommitteeDecisionsBoard3722Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3722", "Site B3722"):
            self.post_ok("/sites", {"name": name, **SITE})
        a = self.meeting("SC-3722A", "1", "2027-01-15")
        d1 = self.decision(a, "Fix <guard>3722", "=Sara3722", "2027-01-20")
        self.decision(a, "Brief crew3722", "=Sara3722", "2027-01-25")
        d3 = self.decision(a, "Audit store3722", "=Sara3722", "2027-03-01")
        d4 = self.decision(a, "Guard press3722", "Omar3722", "2027-02-01")
        d5 = self.decision(a, "Tag ladder3722", "Omar3722", "2027-02-05")
        self.close_decision(a, d1, "Fix <guard>3722", "=Sara3722", "2027-01-20")
        self.convert(a, d3, "Audit store3722", "=Sara3722", "2027-03-01")
        self.close_decision(a, d4, "Guard press3722", "Omar3722", "2027-02-01")
        self.tag_action = self.convert(
            a, d5, "Tag ladder3722", "Omar3722", "2027-02-05"
        )
        # SC-3722B is recorded on its day: a meeting dated after
        # today is refused (9e505e21). Closures above stand on
        # 2027-02-10, so the as-of board counts them closed.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        b = self.meeting("SC-3722B", "2", "2027-02-20")
        self.decision(b, "Later3722", "=Sara3722", "2027-03-05")
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        gone = self.meeting("SC-3722C", "1", "2027-01-20")
        self.decision(gone, "Withdrawn3722", "Omar3722", "2027-02-01")
        self.post_ok(
            f"/committee/{gone}",
            {
                "form": "withdraw",
                "reason": "Wrong3722",
                "actor": "Dina3722",
                "event_date": "2027-01-21",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))

    def last_id(self, table: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(f"SELECT MAX(id) FROM {table}").fetchone()
        conn.close()
        return int(row[0])

    def meeting(self, meeting_id: str, site_id: str, day: str) -> int:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": site_id,
                "meeting_date": day,
                "chair": "Dina3722",
                "cadence_days": "30",
                "notes": "",
            },
        )
        return self.last_id("committee_meetings")

    def decision(self, meeting: int, text: str, owner: str, due: str) -> int:
        self.post_ok(
            f"/committee/{meeting}",
            {"form": "decision", "decision": text, "owner": owner, "due_date": due},
        )
        return self.last_id("committee_decisions")

    def convert(
        self, meeting: int, decision_id: int, title: str, owner: str, due: str
    ) -> int:
        self.post_ok(
            f"/committee/{meeting}",
            {
                "form": "convert",
                "decision_id": str(decision_id),
                "title": title,
                "owner": owner,
                "due_date": due,
            },
        )
        return self.last_id("actions")

    def close_decision(
        self, meeting: int, decision_id: int, title: str, owner: str, due: str
    ) -> None:
        action_id = self.convert(meeting, decision_id, title, owner, due)
        self.post_ok(
            f"/actions/{action_id}",
            {
                "form": "close",
                "evidence_note": f"{title} done3722",
                "verified_by": "Vera3722",
            },
        )

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/committee-decisions-board?asof={ASOF}")
        for needle in (
            "Committee decisions board",
            "owners: 2",
            "decisions: 5",
            "converted: 4",
            "never converted: 1",
            "closed: 2",
            "open: 3",
            "overdue: 2",
            "closed share: 40.00%",
            "withdrawn-meeting decisions: 1",
            "after as-of: 1",
            "33.33%",
            "50.00%",
            "Brief crew3722",
            "16 days past due",
            "Tag ladder3722",
            "5 days past due",
        ):
            self.assertIn(needle, body)
        status, _h, text = self.c.request(
            "GET", f"/committee-decisions-board.csv?asof={ASOF}"
        )
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r[0] == ASOF for r in rows[1:]))
        self.assertIn("'=Sara3722", text)
        self.post_ok(
            f"/actions/{self.tag_action}",
            {
                "form": "close",
                "evidence_note": "Tag done3722",
                "verified_by": "Vera3722",
            },
        )
        moved = self.get_ok(f"/committee-decisions-board?asof={ASOF}")
        self.assertIn("closed: 3", moved)
        self.assertIn("open: 2", moved)
        self.assertIn("overdue: 1", moved)
        self.assertIn("closed share: 60.00%", moved)

    def test_no_asof_and_bad_asof(self) -> None:
        body = self.get_ok("/committee-decisions-board")
        self.assertIn("no date is assumed", body)
        self.assertIn("closed share: undefined", body)
        bad = self.get_ok("/committee-decisions-board?asof=2027-13-40")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("decisions:", bad)
        _status, _h, text = self.c.request("GET", "/committee-decisions-board.csv")
        self.assertIn("asof is empty", text)


if __name__ == "__main__":
    unittest.main()
