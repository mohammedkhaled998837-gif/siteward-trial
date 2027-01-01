"""Signer board: a respelled signer counts once.

Hand calculation first, as of 2027-02-10:
- "Mona 101000" signed JHA-A101000 at Site A101000 on
  2027-01-20, still the current signed revision.
- The same signer typed respelled "mona  101000" signed
  JHA-B101000 at Site B101000 on 2027-02-01, then that
  analysis was revised on 2027-02-05, so the signing is
  superseded. One Mona row: live 2, still current 1,
  superseded 1, withdrawn 0, after as-of 0, current share
  50.00%, sites 2, analyses 2, latest JHA-B101000 on
  2027-02-01 (9 days before), oldest still current
  JHA-A101000 since 2027-01-20 (21 days).
- Omar101000 signed JHA-C101000 at Site A101000 on
  2027-02-08, still current: live 1, share 100.00%.
Totals: signers 2, live signings 3, still current 2,
superseded 1, withdrawn 0, after as-of 0, current share
66.67%. CSV header + 2 rows, "Mona 101000" once, live
signings in the rows sum to 3.
Reviewing and signing JHA-B101000 again from its screen on
2027-02-10 as "MONA 101000" moves the board: signers still
2, live 4, still current 3, superseded 1, share 75.00%.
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


class SignerBoardRespelledWd101000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 20)))
        for name in ("Site A101000", "Site B101000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Signer Co101000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        self.signed("JHA-A101000", 1, "Mona 101000", "2027-01-20")
        self.b = self.signed("JHA-B101000", 2, "mona  101000", "2027-02-01")
        self.post_ok(
            f"/jha/{self.b}",
            {
                "form": "revise",
                "reason": "Job changed101000",
                "revised_by": "Rana101000",
                "revised_date": "2027-02-05",
                "review_due_date": "2027-08-05",
            },
        )
        self.signed("JHA-C101000", 1, "Omar101000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[:400]))

    def signed(self, jha_id: str, site_id: int, signer: str, when: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": str(site_id),
                "task": f"Task {jha_id}",
                "location": "Bay101000",
                "prepared_by": "Dina101000",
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
                "step": "Isolate101000",
                "hazard": "Start-up101000",
                "control_kind": "engineering",
                "controls": "Lock101000",
                "responsible": "Nadia101000",
            },
        )
        self.review_sign(pk, signer, when)
        return pk

    def review_sign(self, pk: int, signer: str, when: str) -> None:
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Vera101000",
                "review_date": when,
                "review_notes": "Walked101000",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {"form": "sign", "signer": signer, "sign_date": when},
        )

    def board(self) -> str:
        status, _h, body = self.c.request("GET", f"/signer-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        return body

    def test_respelled_signer_counts_once(self) -> None:
        body = self.board()
        for text in (
            "signers: 2",
            "live signings: 3",
            "still current: 2",
            "superseded: 1",
            "withdrawn: 0",
            "after as-of: 0",
            "current share: 66.67%",
            (
                "2 live signings · 1 still current · 1 superseded · "
                "0 withdrawn · 0 after as-of · 2 sites · 2 analyses"
            ),
            "JHA-B101000 at Site B101000 on 2027-02-01, 9 days before",
            "oldest still current JHA-A101000 since 2027-01-20, 21 days",
            "Omar101000",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Mona 101000"), 1)
        self.assertNotIn("mona  101000", body)
        status, _h, csv_body = self.c.request("GET", f"/signer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]], ["Mona 101000", "Omar101000"])
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = rows[1]
        self.assertEqual(mona[2:8], ["2", "1", "1", "0", "0", "50.00%"])
        # Signing the revised analysis again from its screen,
        # the signer typed in capitals, moves the same row.
        self.review_sign(self.b, "MONA 101000", "2027-02-10")
        body = self.board()
        self.assertIn("signers: 2", body)
        self.assertIn("live signings: 4", body)
        self.assertIn("still current: 3", body)
        self.assertIn("superseded: 1", body)
        self.assertIn("current share: 75.00%", body)


if __name__ == "__main__":
    unittest.main()
