"""JHA board: analyses per site at an entered date.

Hand calculation first (OSHA's job hazard analysis guidance: break
the job into steps, hazards, controls, then review and update it
as the job changes; no source sets a review period, so the
review-due date stays the one the manager entered per analysis
and the board is read at a date the manager enters), as of
2027-02-10:
- Site A3450: JHA-A1-3450 signed, prepared 2027-01-04, review due
  2027-01-20, overdue 21 days, 2 steps; JHA-A2-3450 draft,
  prepared 2027-02-01, due 2027-03-01, in date, 1 step;
  JHA-A3-3450 withdrawn (due 2027-01-15) counted apart, never
  overdue. Live 1, draft 1, reviewed 0, signed 1, withdrawn 1,
  overdue review 1, steps 3, signed share 1/1 = 100.00%, oldest
  overdue JHA-A1-3450 at 21 days.
- Site B3450: JHA-B1-3450 reviewed, prepared 2027-01-15, due
  2027-02-10, due today (not overdue), 3 steps. Live 1,
  reviewed 1, signed share 0/1 = 0.00%.
- Site C3450: no analysis, no live analysis, share undefined.
- Site =D3450: JHA-D1-3450 prepared 2027-02-15, after the as-of
  date, so it enters no live count; prepared after as-of 1 and
  the site has no live analysis then.
Totals: sites 4, with live analysis 2, no live analysis 2,
live analyses 2, draft 1, reviewed 1, signed 1, withdrawn 1,
prepared after as-of 1, overdue review 1, due today 1, steps 6.
CSV: header + 4 rows (one per site), asof in every row, the
formula-leading site escaped.
Signing JHA-B1-3450 on its screen moves the board: signed 2,
reviewed 0, B's signed share 100.00%.
Recalculated for the draft rule (17f47735, case 15: a draft
enters no live count): A live is the signed analysis alone, so
live analyses 2 not 3 and A's signed share 1/1 = 100.00% not
1/2; draft still counted apart as 1. Today is pinned
2027-02-16, after JHA-D1-3450's prepared date, because a
prepared date after today is refused (f3d1e62a); the board is
still read as of 2027-02-10.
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

SITE = {
    "street_address": "1 Dock Rd",
    "city": "Springfield",
    "state": "IL",
    "zip": "62701",
    "naics_code": "236220",
    "ein_number": "123456789",
    "size_code": "21",
    "establishment_type": "1",
    "opened_date": "2026-11-02",
    "expected_duration": "one_year_or_longer",
    "log_arrangement": "own_log",
    "is_establishment": "1",
}
ASOF = "2027-02-10"


class JhaBoard3450Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 16)))
        for name in ("Site A3450", "Site B3450", "Site C3450", "=D3450"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith("303"), (status, body[-300:]))
        self.jha("JHA-A1-3450", "1", "2027-01-04", "2027-01-20", steps=2)
        self.act("JHA-A1-3450", "review", "2027-01-05")
        self.act("JHA-A1-3450", "sign", "2027-01-06")
        self.jha("JHA-A2-3450", "1", "2027-02-01", "2027-03-01", steps=1)
        self.jha("JHA-A3-3450", "1", "2027-01-10", "2027-01-15", steps=1)
        self.act("JHA-A3-3450", "withdraw", "2027-01-12")
        self.jha("JHA-B1-3450", "2", "2027-01-15", "2027-02-10", steps=3)
        self.act("JHA-B1-3450", "review", "2027-01-16")
        self.jha("JHA-D1-3450", "4", "2027-02-15", "2027-03-15", steps=1)

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def pk(self, jha_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM job_hazard_analyses WHERE jha_id=?", (jha_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def jha(self, jha_id: str, site: str, prepared: str, due: str, steps: int) -> None:
        self.post_ok(
            "/jha",
            {
                "jha_id": jha_id,
                "site_id": site,
                "task": f"Task {jha_id}",
                "location": "Bay3450",
                "prepared_by": "Dina3450",
                "prepared_date": prepared,
                "review_due_date": due,
            },
        )
        for n in range(1, steps + 1):
            self.post_ok(
                f"/jha/{self.pk(jha_id)}",
                {
                    "form": "add_step",
                    "step": f"Step {n} {jha_id}",
                    "hazard": "Hazard3450",
                    "control_kind": "engineering",
                    "controls": "Guard3450",
                    "responsible": "Nadia3450",
                },
            )

    def act(self, jha_id: str, form: str, day: str) -> None:
        fields = {
            "review": {
                "form": "review",
                "reviewer": "Vera3450",
                "review_date": day,
                "review_notes": "Walked3450",
            },
            "sign": {"form": "sign", "signer": "Dina3450", "sign_date": day},
            "withdraw": {
                "form": "withdraw",
                "reason": "Task dropped3450",
                "actor": "Dina3450",
                "event_date": day,
            },
        }[form]
        self.post_ok(f"/jha/{self.pk(jha_id)}", fields)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_counts_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/jha-board?asof={ASOF}")
        self.assertIn("JHA board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("with live analysis: 2", body)
        self.assertIn("no live analysis: 2", body)
        self.assertIn("live analyses: 2", body)
        self.assertIn("draft: 1", body)
        self.assertIn("reviewed: 1", body)
        self.assertIn("signed: 1", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("prepared after as-of: 1", body)
        self.assertIn("overdue review: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("steps: 6", body)
        self.assertIn("JHA-A1-3450", body)
        self.assertIn("overdue 21 days", body)
        self.assertIn("100.00%", body)
        self.assertIn("0.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3450", body)
        self.assertNotIn("JHA-D1-3450", body)

        rows = list(csv.reader(io.StringIO(self.get_ok(f"/jha-board.csv?asof={ASOF}"))))
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3450", flat)
        self.assertIn("100.00%", flat)
        self.assertIn("undefined", flat)

        self.act("JHA-B1-3450", "sign", "2027-02-10")
        body = self.get_ok(f"/jha-board?asof={ASOF}")
        self.assertIn("signed: 2", body)
        self.assertIn("reviewed: 0", body)
        self.assertIn("100.00%", body)

    def test_no_asof_no_overdue_and_bad_asof_named(self) -> None:
        body = self.get_ok("/jha-board")
        self.assertIn("JHA board", body)
        self.assertNotIn("overdue review: 1", body)
        _status, _h, body = self.c.request("GET", "/jha-board.csv")
        self.assertIn("asof is empty", str(body))
        body = self.get_ok("/jha-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("overdue review: 1", body)
