"""Committee board: latest live meeting per site at an entered date.

Hand calculation first (OSHA worker-participation guidance names
establishing a safety committee as a way workers partner in safety
planning; no federal rule sets the cadence, so it stays the one
entered per meeting and the board is read at a date the manager
enters), as of 2027-02-10:
- Site A3400: old meeting 2026-12-01 cadence 30 (superseded),
  latest 2027-01-01 cadence 30, next due 2027-01-31, overdue
  10 days. Latest attendees present 3, absent 1, share 75.00%.
  Decisions on live meetings: old due 2026-12-10 unconverted
  (overdue), latest due 2027-01-05 unconverted (overdue) and
  due 2027-03-01 converted to an open action: decisions 3,
  open 3, overdue 2.
- Site B3400: latest 2027-01-11 cadence 30, next due 2027-02-10,
  due today. Attendees present 2, absent 0, share 100.00%.
  One decision due 2027-02-10, open, not overdue.
- Site C3400: no meeting, no live meeting, share undefined.
- Site =D3400: one withdrawn meeting only, no live meeting,
  withdrawn 1.
Totals: sites 4, with live meeting 2, no live meeting 2,
overdue 1, due today 1, in date 0, live meetings 3, withdrawn 1,
decisions 4, open decisions 4, overdue decisions 2.
CSV: header + 4 rows (one per site), asof in every row, the
formula-leading site escaped.
Recording a new A3400 meeting on 2027-02-09 cadence 30 (due
2027-03-11, no attendees yet) moves the board: A in date,
overdue sites 0, its attendance share undefined, never zero.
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


class CommitteeBoard3400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3400", "Site B3400", "Site C3400", "=D3400"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        self.meeting("SC-A0-3400", "1", "2026-12-01")
        self.meeting("SC-A1-3400", "1", "2027-01-01")
        self.meeting("SC-B1-3400", "2", "2027-01-11")
        self.meeting("SC-D1-3400", "4", "2027-01-05")
        old_a = self.meeting_pk("SC-A0-3400")
        latest_a = self.meeting_pk("SC-A1-3400")
        self.decision(old_a, "Old decision3400", "2026-12-10")
        self.decision(latest_a, "Late decision3400", "2027-01-05")
        self.decision(latest_a, "Converted decision3400", "2027-03-01")
        converted = self.decision_pk("Converted decision3400")
        self.post_ok(
            f"/committee/{latest_a}",
            {
                "form": "convert",
                "decision_id": str(converted),
                "title": "Converted decision3400",
                "owner": "Nadia3400",
                "due_date": "2027-03-01",
            },
        )
        for name, present in (
            ("W3400", "present"),
            ("Nadia3400", "present"),
            ("Omar3400", "present"),
            ("Vera3400", "absent"),
        ):
            self.post_ok(
                f"/committee/{latest_a}",
                {
                    "form": "attendee",
                    "name": name,
                    "role": "member",
                    "present": present,
                },
            )
        latest_b = self.meeting_pk("SC-B1-3400")
        for name in ("W3400", "Nadia3400"):
            self.post_ok(
                f"/committee/{latest_b}",
                {
                    "form": "attendee",
                    "name": name,
                    "role": "member",
                    "present": "present",
                },
            )
        self.decision(latest_b, "Due today decision3400", "2027-02-10")
        self.post_ok(
            f"/committee/{self.meeting_pk('SC-D1-3400')}",
            {
                "form": "withdraw",
                "reason": "Wrong site3400",
                "actor": "Dina3400",
                "event_date": "2027-01-06",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def meeting(self, meeting_id: str, site: str, day: str) -> None:
        self.post_ok(
            "/committee",
            {
                "meeting_id": meeting_id,
                "site_id": site,
                "meeting_date": day,
                "chair": "Dina3400",
                "cadence_days": "30",
                "notes": "",
            },
        )

    def decision(self, meeting_pk: int, text: str, due: str) -> None:
        self.post_ok(
            f"/committee/{meeting_pk}",
            {
                "form": "decision",
                "decision": text,
                "owner": "Nadia3400",
                "due_date": due,
            },
        )

    def meeting_pk(self, meeting_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM committee_meetings WHERE meeting_id=?", (meeting_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def decision_pk(self, text: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM committee_decisions WHERE decision=?", (text,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_board_states_csv_and_screen_moves(self) -> None:
        body = self.get_ok(f"/committee-board?asof={ASOF}")
        self.assertIn("Committee board", body)
        self.assertIn("sites: 4", body)
        self.assertIn("with live meeting: 2", body)
        self.assertIn("no live meeting: 2", body)
        self.assertIn("overdue: 1", body)
        self.assertIn("due today: 1", body)
        self.assertIn("in date: 0", body)
        self.assertIn("live meetings: 3", body)
        self.assertIn("withdrawn: 1", body)
        self.assertIn("decisions: 4", body)
        self.assertIn("open decisions: 4", body)
        self.assertIn("overdue decisions: 2", body)
        self.assertIn("SC-A1-3400", body)
        self.assertIn("2027-01-31", body)
        self.assertIn("overdue 10 days", body)
        self.assertIn("75.00%", body)
        self.assertIn("100.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("Site C3400", body)

        rows = list(
            csv.reader(io.StringIO(self.get_ok(f"/committee-board.csv?asof={ASOF}")))
        )
        self.assertEqual(len(rows), 5)  # header + 4 sites
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=D3400", flat)
        self.assertIn("75.00%", flat)

        self.meeting("SC-A2-3400", "1", "2027-02-09")
        body = self.get_ok(f"/committee-board?asof={ASOF}")
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("2027-03-11", body)
        self.assertIn("undefined", body)

    def test_later_meetings_enter_no_count(self) -> None:
        # Read at 2027-01-03, before B's meeting (2027-01-11) and
        # D's withdrawn meeting (2027-01-05): only A has live
        # meetings by then (old + latest = 2 live, latest due
        # 2027-01-31, in date), withdrawn 0, A's decisions 3,
        # open 3, overdue 1 (the old one).
        body = self.get_ok("/committee-board?asof=2027-01-03")
        self.assertIn("with live meeting: 1", body)
        self.assertIn("no live meeting: 3", body)
        self.assertIn("overdue: 0", body)
        self.assertIn("in date: 1", body)
        self.assertIn("live meetings: 2", body)
        self.assertIn("withdrawn: 0", body)
        self.assertIn("decisions: 3", body)
        self.assertIn("overdue decisions: 1", body)
        self.assertNotIn("SC-B1-3400", body)

    def test_no_asof_no_counts_and_bad_asof_named(self) -> None:
        body = self.get_ok("/committee-board")
        self.assertIn("Committee board", body)
        self.assertIn("no live meeting: 2", body)
        self.assertNotIn("overdue: 1", body)
        _status, _h, body = self.c.request("GET", "/committee-board.csv")
        self.assertIn("asof is empty", str(body))
        body = self.get_ok("/committee-board?asof=not-a-date")
        self.assertIn("not-a-date", body)
        self.assertNotIn("overdue: 1", body)
