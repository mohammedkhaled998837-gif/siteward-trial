"""Reviser board: a respelled reviser counts once.

Hand calculation first, as of 2027-02-10:
- "Mona 103000": JHA-A103000 site A revised 2027-01-22, reviewed
  2027-01-24, signed again 2027-01-25.
- Same reviser respelled "mona  103000": JHA-B103000 site B
  revised 2027-02-01, not signed again, still open waiting
  9 days.
- Omar103000: JHA-D103000 site A revised 2027-02-08, still open.
Expected: revisers 2, live revisions 3, signed again 1, still
open 2, signed-again share 33.33%. Mona row under her first
recorded spelling: 2 live, 1 signed again, 1 still open, share
50.00%, 2 sites, 2 analyses, latest JHA-B103000 on 2027-02-01,
9 days before, oldest still open JHA-B103000 waiting 9 days.
CSV header + 2 rows, "Mona 103000" once, live sum 3. Signing
JHA-B103000 on the screen moves the board: signed again 2,
still open 1, share 66.67%, revisers still 2.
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


class ReviserBoardRespelledWd103100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A103000", "Site B103000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reviser Co103000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.a = self.revised("JHA-A103000", 1, "Mona 103000", "2027-01-22")
        self.sign_again(self.a, "2027-01-24", "2027-01-25")
        self.b = self.revised("JHA-B103000", 2, "mona  103000", "2027-02-01")
        self.d = self.revised("JHA-D103000", 1, "Omar103000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[:400]))

    def revised(self, jha_id: str, site_id: int, by: str, when: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": str(site_id),
                "task": f"Task {jha_id}",
                "location": "Bay103000",
                "prepared_by": "Dina103000",
                "prepared_date": "2027-01-04",
                "review_due_date": "2027-07-04",
            },
        )
        conn = sqlite3.connect(self.db)
        pk = int(
            conn.execute(
                "SELECT id FROM job_hazard_analyses WHERE jha_id=?", (jha_id,)
            ).fetchone()[0]
        )
        conn.close()
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": "Isolate103000",
                "hazard": "Start-up103000",
                "control_kind": "engineering",
                "controls": "Lock103000",
                "responsible": "Nadia103000",
            },
        )
        self.sign_again(pk, "2027-01-06", "2027-01-07")
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "revise",
                "reason": "Job changed103000",
                "revised_by": by,
                "revised_date": when,
                "review_due_date": "2027-08-04",
            },
        )
        return pk

    def sign_again(self, pk: int, review: str, sign: str) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Vera103000",
                "review_date": review,
                "review_notes": "Walked103000",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": "Dina103000", "sign_date": sign},
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/reviser-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_respelled_reviser_counts_once(self) -> None:
        body = self.board()
        for text in (
            "revisers: 2",
            "live revisions: 3",
            "signed again: 1",
            "still open: 2",
            "signed-again share: 33.33%",
            (
                "2 live revisions · 1 signed again · 1 still open · "
                "0 withdrawn · 0 after as-of · 2 sites · 2 analyses"
            ),
            "JHA-B103000 at Site B103000 on 2027-02-01, 9 days before",
            "oldest still open JHA-B103000 since 2027-02-01, waiting 9 days",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Mona 103000"), 1)
        status, _h, body = self.c.request("GET", f"/reviser-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 103000"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = next(r for r in rows if r[1] == "Mona 103000")
        self.assertEqual(mona[2:8], ["2", "1", "1", "0", "0", "50.00%"])
        self.sign_again(self.b, "2027-02-10", "2027-02-10")
        body = self.board()
        self.assertIn("revisers: 2", body)
        self.assertIn("signed again: 2", body)
        self.assertIn("still open: 1", body)
        self.assertIn("signed-again share: 66.67%", body)


if __name__ == "__main__":
    unittest.main()
