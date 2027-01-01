"""Preparer board: a respelled preparer is one row, counts stand.

Hand calculation first (today 2027-01-11, board as of
2027-01-11, analyses created on the JHA screen, one site; a
draft enters no live count, so the live analyses are the
reviewed ones and the drafts are named apart):
- JHA-73100 prepared by "Mona 73100" on 2027-01-04, review due
  2027-01-09, one step, reviewed 2027-01-07: live, overdue
  2 days.
- JHA-73101 prepared by "mona  73100" (lowercase, double space --
  the same preparer respelled) on 2027-01-05, due 2027-04-10,
  one step, reviewed: live, not overdue.
- JHA-73102 prepared by Omar73100 on 2027-01-06, due
  2027-04-10, one step, reviewed: live.
- Drafts, none overdue: JHA-73103 by "Mona 73100" prepared
  2027-01-02, JHA-73104 by "mona  73100" prepared
  2027-01-03, JHA-73105 by Omar73100 prepared 2027-01-03,
  all due 2027-04-10.
Board: preparers 2 (not 3), live 3, draft 3, reviewed 3,
signed 0, overdue review 1, due today 0, signed share 0.00%,
steps 3, withdrawn 0, prepared after as-of 0. Mona's row:
2 live, draft 2, reviewed 2, signed 0, sites 1, steps 2,
overdue review 1, oldest overdue JHA-73100 due 2027-01-09,
overdue 2 days, latest live JHA-73101 prepared 2027-01-05,
6 days before, signed share 0.00%. CSV header + 2 rows,
preparer "Mona 73100" once, live sums to 3.
"""

import csv
import io
import os
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-01-11"


class PreparerBoardRespelledWd73100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "JHA Site73100",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.jha(
            "JHA-73100", "Deck pour73100", "Mona 73100", "2027-01-04", "2027-01-09"
        )
        self.jha(
            "JHA-73101", "Roof work73100", "mona  73100", "2027-01-05", "2027-04-10"
        )
        self.jha("JHA-73102", "Lift plan73100", "Omar73100", "2027-01-06", "2027-04-10")
        self.jha(
            "JHA-73103",
            "Formwork73100",
            "Mona 73100",
            "2027-01-02",
            "2027-04-10",
            reviewed=False,
        )
        self.jha(
            "JHA-73104",
            "Rebar73100",
            "mona  73100",
            "2027-01-03",
            "2027-04-10",
            reviewed=False,
        )
        self.jha(
            "JHA-73105",
            "Crane pick73100",
            "Omar73100",
            "2027-01-03",
            "2027-04-10",
            reviewed=False,
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path, fields):
        status, headers, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-300:]))
        return headers

    def jha(
        self,
        jha_id: str,
        task: str,
        preparer: str,
        prepared: str,
        due: str,
        reviewed: bool = True,
    ) -> None:
        headers = self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": "1",
                "task": task,
                "location": "Level 73100",
                "prepared_by": preparer,
                "prepared_date": prepared,
                "review_due_date": due,
            },
        )
        if not reviewed:
            return
        pk = dict(headers).get("Location", "").rstrip("/").rsplit("/", 1)[-1]
        self.assertTrue(pk.isdigit(), headers)
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "add_step",
                "step": f"Step for {task}",
                "hazard": "Fall73100",
                "control_kind": "engineering",
                "controls": "Guardrail73100",
                "responsible": "Foreman73100",
            },
        )
        self.post_ok(
            f"/jha/{pk}",
            {
                "form": "review",
                "reviewer": "Ruth73100",
                "review_date": "2027-01-07",
                "review_notes": "Checked73100",
            },
        )

    def test_respelled_preparer_is_one_row(self) -> None:
        status, _h, body = self.c.request("GET", f"/preparer-board?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        for needle in (
            "preparers: 2",
            "live: 3",
            "draft: 3",
            "reviewed: 3",
            "signed: 0",
            "withdrawn: 0",
            "overdue review: 1",
            "due today: 0",
            "signed share: 0.00%",
            "steps: 3",
            "prepared after as-of: 0",
            "Mona 73100",
            "2 live · draft 2 · reviewed 2 · signed 0 · sites 1 · steps 2",
            "overdue review 1 · due today 0",
            "JHA-73100",
            "due 2027-01-09, overdue 2 days",
            "JHA-73101",
            "prepared 2027-01-05, 6 days before",
        ):
            self.assertIn(needle, body)
        self.assertNotIn("mona  73100", body)
        status, _h, text = self.c.request("GET", f"/preparer-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[1] for r in rows[1:]].count("Mona 73100"), 1)
        self.assertEqual(sum(int(r[2]) for r in rows[1:]), 3)
        mona = next(r for r in rows[1:] if r[1] == "Mona 73100")
        self.assertEqual(mona[2:11], ["2", "2", "2", "0", "1", "0", "0.00%", "1", "2"])
        self.assertEqual(
            mona[11:16], ["JHA-73100", "2027-01-09", "2", "JHA-73101", "2027-01-05"]
        )


if __name__ == "__main__":
    unittest.main()
