"""Reviewer board counts a respelled reviewer once.

Hand calculation first, today/as-of 2027-02-10:
- "Mona 84000" reviews JHA-84000 (site A84000) 2027-01-20,
  signed 2027-01-22.
- "mona  84000" (same reviewer respelled) reviews JHA-84001
  (site B84000) 2027-02-01, awaiting sign-off.
- Omar84000 reviews JHA-84002 (site A84000) 2027-02-08,
  awaiting.
Expected: reviewers 2, live 3, signed 1, awaiting 2, signed
share 33.33%. Mona: live 2, signed 1, awaiting 1, share
50.00%, sites 2, analyses 2, latest JHA-84001 2027-02-01,
9 days before, oldest awaiting waiting 9 days. Omar live 1,
share 0.00%, latest 2 days before. CSV header + 2 rows,
Mona once, live sum 3.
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


class ReviewerBoardRespelledWd84000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A84000", "Site B84000"):
            self.post_ok("/sites", {"name": name, **SITE})
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Reviewer Co84000",
                "import_date_format": "DMY",
                "hours_grain": "worker",
            },
        )
        a = self.reviewed("JHA-84000", 1, "Mona 84000", "2027-01-20")
        self.post_ok(
            f"/jha/{a}",
            {"form": "sign", "signer": "Dina84000", "sign_date": "2027-01-22"},
        )
        self.reviewed("JHA-84001", 2, "mona  84000", "2027-02-01")
        self.reviewed("JHA-84002", 1, "Omar84000", "2027-02-08")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[:400]))

    def reviewed(self, jha_id: str, site_id: int, by: str, when: str) -> int:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": str(site_id),
                "task": f"Task {jha_id}",
                "location": "Bay84000",
                "prepared_by": "Dina84000",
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
                "step": "Isolate84000",
                "hazard": "Start-up84000",
                "control_kind": "engineering",
                "controls": "Lock84000",
                "responsible": "Nadia84000",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": by,
                "review_date": when,
                "review_notes": "Walked84000",
            },
        )
        return pk

    def test_respelled_reviewer_counted_once(self) -> None:
        status, _h, body = self.c.request("GET", f"/reviewer-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        for text in (
            "reviewers: 2",
            "live reviews: 3",
            "signed: 1",
            "awaiting sign-off: 2",
            "signed share: 33.33%",
            (
                "2 live reviews · 1 signed · 1 awaiting sign-off · "
                "0 withdrawn · 0 after as-of · 2 sites · 2 analyses"
            ),
            "JHA-84001 at Site B84000 on 2027-02-01, 9 days before",
            "oldest awaiting sign-off JHA-84001 since 2027-02-01, waiting 9 days",
            "Omar84000",
            "JHA-84002 at Site A84000 on 2027-02-08, 2 days before",
        ):
            self.assertIn(text, body)
        self.assertEqual(body.count("Mona 84000"), 1)
        self.assertNotIn("mona  84000", body)
        status, _h, body = self.c.request("GET", f"/reviewer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = [r for r in rows[1:] if "84000" in r[1] and "Omar" not in r[1]]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0][1], "Mona 84000")
        self.assertEqual(mona[0][2:8], ["2", "1", "1", "0", "0", "50.00%"])
