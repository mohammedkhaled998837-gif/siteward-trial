"""Toolbox board: talks per site at an entered date and cadence.

Hand calculation first (29 CFR 1926.21(b)(2) sets no frequency, so
the cadence stays the one the manager enters), as of 2027-02-10,
cadence 7 days:
- Site A3505 (Ana/Ben/Cleo): talk 2027-01-27 present 2 of 3, talk
  2027-02-03 present 3 of 3; talk 2027-02-05 withdrawn apart; talk
  2027-02-17 is after the as-of date and enters no count. Live 2,
  present 5, expected 6, missing 1, share 5/6 = 83.33%, latest
  2027-02-03 (7 days ago), next due 2027-02-10, due today.
- Site B3505 (Dan/Eve): talk 2027-01-20 present 1 of 2. Live 1,
  share 50.00%, latest 21 days ago, next due 2027-01-27,
  overdue 14 days.
- Site C3505: no talk, share undefined.
- Site =D3505 (Fay): talk 2027-02-09 present 1 of 1, share
  100.00%, next due 2027-02-16, in date.
Totals: sites 4, with talk 3, without talk 1, overdue 1, due
today 1, in date 1, live talks 4, present 7, expected 9,
missing 2, share 7/9 = 77.78%, withdrawn 1, after as-of 1.
CSV: header + 4 rows, as-of and cadence in every row, the
formula-leading site escaped.
Recording a B talk on 2027-02-10 (present 2 of 2) on the toolbox
screen moves the board: B live 2, present 3, expected 4, share
75.00%, in date; totals live 5, present 9, expected 11, share
81.82%, overdue 0.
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
BOARD = "/toolbox-board?asof=2027-02-10&cadence_days=7"


class ToolboxBoard3505Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 10)))
        for name in ("Site A3505", "Site B3505", "Site C3505", "=D3505"):
            status, _h, body = self.c.post("/sites", {"name": name, **SITE})
            self.assertTrue(status.startswith(("200", "303")), (status, body[-300:]))
        conn = sqlite3.connect(self.db)
        conn.executemany(
            "INSERT INTO workers(employee_id,full_name,site_id) VALUES(?,?,?)",
            [
                ("W3505-A", "Ana3505", 1),
                ("W3505-B", "Ben3505", 1),
                ("W3505-C", "Cleo3505", 1),
                ("W3505-D", "Dan3505", 2),
                ("W3505-E", "Eve3505", 2),
                ("W3505-F", "Fay3505", 4),
            ],
        )
        conn.commit()
        conn.close()
        self.talk(1, "2027-01-27", "Falls3505", [1, 2])
        self.talk(1, "2027-02-03", "Guarding3505", [1, 2, 3])
        self.talk(1, "2027-02-05", "Ladders3505", [1])
        self.talk(1, "2027-02-17", "Heat3505", [1, 2, 3])
        self.talk(2, "2027-01-20", "Electrical3505", [4])
        self.talk(4, "2027-02-09", "Heat3505", [6])
        self.post_ok("/toolbox/3/withdraw", {"reason": "Wrong sheet3505"})

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-300:]))

    def talk(self, site: int, day: str, topic: str, present: list[int]) -> None:
        fields = {
            "site_id": str(site),
            "talk_date": day,
            "topic": topic,
            "presenter": "Dina3505",
            "notes": "",
        }
        for worker in present:
            fields[f"attendee_{worker}"] = "1"
        self.post_ok("/toolbox", fields)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-300:]))
        return body

    def test_board_counts_share_and_states(self) -> None:
        body = self.get_ok(BOARD)
        for needle in (
            "sites: 4",
            "with talk: 3",
            "without talk: 1",
            "overdue: 1",
            "due today: 1",
            "in date: 1",
            "live talks: 4",
            "present: 7",
            "expected: 9",
            "missing: 2",
            "attendance share: 77.78%",
            "withdrawn: 1",
            "after as-of: 1",
            "83.33%",
            "50.00%",
            "100.00%",
            "undefined",
            "2027-02-03",
            "Guarding3505",
            "overdue, 14 days",
            "no talk",
            "/toolbox-board.csv?asof=2027-02-10&amp;cadence_days=7",
        ):
            self.assertIn(needle, body)

    def test_csv_rows_escaped_asof_every_row(self) -> None:
        body = self.get_ok("/toolbox-board.csv?asof=2027-02-10&cadence_days=7")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0][0], "asof")
        for row in rows[1:]:
            self.assertEqual(row[0], "2027-02-10")
            self.assertEqual(row[1], "7")
        by_site = {row[2]: row for row in rows[1:]}
        self.assertIn("'=D3505", by_site)
        a = by_site["Site A3505"]
        self.assertIn("83.33%", a)
        self.assertIn("2027-02-10", a)
        self.assertIn("due today", a)
        c = by_site["Site C3505"]
        self.assertIn("undefined", c)
        self.assertIn("no talk", c)

    def test_recording_talk_moves_board_and_refusals(self) -> None:
        self.talk(2, "2027-02-10", "Scaffolds3505", [4, 5])
        body = self.get_ok(BOARD)
        for needle in (
            "overdue: 0",
            "live talks: 5",
            "present: 9",
            "expected: 11",
            "attendance share: 81.82%",
            "75.00%",
        ):
            self.assertIn(needle, body)
        no_asof = self.get_ok("/toolbox-board")
        self.assertIn("live talks: 6", no_asof)
        self.assertIn("undefined", no_asof)
        self.assertNotIn("overdue:", no_asof)
        bad = self.get_ok("/toolbox-board?asof=2027-13-40&cadence_days=7")
        self.assertIn("2027-13-40", bad)
        self.assertNotIn("live talks:", bad)
        bad_cadence = self.get_ok("/toolbox-board?asof=2027-02-10&cadence_days=0")
        self.assertIn("cadence", bad_cadence)
        self.assertNotIn("live talks:", bad_cadence)
        _status, _h, body = self.c.request("GET", "/toolbox-board.csv")
        self.assertIn("asof is empty", body)
