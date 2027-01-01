"""Air tester board: atmospheric readings per air tester at a date.

Hand calculation first (README, Confined-space entries: the
permit names atmospheric test results with tester names and
times, 1926.1206; limits are entered per reading, the program
holds none of its own and preselects none; a reading beyond its
entered limit refuses the entry, so stored readings are within
their entered limits).

Entries through the confined-entries screen:
- CE-3953A 2027-02-01: oxygen 20.9 at_least 19.5 % (margin 1.4)
  and H2S3953 5 at_most 10 ppm (margin 5), tester =Mona3953 <x>.
- CE-3953B 2027-02-03: oxygen 20.5 at_least 19.5 % (margin 1.0)
  and CO3953 20 at_most 35 ppm (margin 15), tester Omar3953.
- CE-3953C 2027-02-02: CO3953 10 at_most 35 ppm by Sara3953,
  then the entry is withdrawn, so its reading is apart.
- CE-3953D 2027-02-12: oxygen 21 by Sara3953, after as-of.

Read as of 2027-02-10: air testers 3, live readings 4, entries
covered 2, withdrawn-entry readings 1, tested after as-of 1.
- =Mona3953 <x>: readings 2, entries 1, substances 2,
  at_least 1, at_most 1, share 2/4 = 50.00%, smallest
  margin 1.4, latest H2S3953 5 ppm in CE-3953A.
- Omar3953: readings 2, share 50.00%, smallest margin 1.0,
  latest CO3953 20 ppm in CE-3953B.
- Sara3953: readings 0, share undefined, none tested.
As of 2027-01-31: live readings 0, share undefined, after 6
(all six readings, the withdrawn one among them). CSV
header + 3 rows, asof in every row, formula tester escaped.
Recording CE-3953E on 2027-02-05 with oxygen 20.1 by Sara3953
(margin 0.6) on the entry screen moves the board: live
readings 5, Sara3953 1 reading, share 20.00%, margin 0.6.
"""

import csv
import io
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client

ASOF = "2027-02-10"


class AirTesterBoard3953Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        # Today is CE-3953D entry day: a future entry is refused (545d7a46).
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 12)))
        self.post_ok(
            "/settings",
            {"company_name": "Board3953 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm3953",
                "street_address": "1 Tank Way",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "Ann3953,Ann3953,Fitter,Tank Farm3953,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Ben3953,Ben3953,Fitter,Tank Farm3953,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster3953.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        for day in ("01", "02", "03", "05", "12"):
            self.post_ok(
                "/permits",
                {
                    "permit_id": f"CS-3953-{day}",
                    "type": "confined_space",
                    "site": "Tank Farm3953",
                    "location": "Tank 43953",
                    "company_id": "OWN",
                    "issued_by": "Dan3953",
                    "starts_at": f"2027-02-{day}T08:00",
                    "ends_at": f"2027-02-{day}T16:00",
                    "workers": "Ann3953;Ben3953",
                    "controls": "attendant Cara3953; rescue team on call",
                    "work_ended_at": "",
                },
            )
        self.entry(
            "CE-3953A",
            "01",
            "oxygen,20.9,at_least,19.5,%,=Mona3953 <x>,2027-02-01 08:55\n"
            "H2S3953,5,at_most,10,ppm,=Mona3953 <x>,2027-02-01 08:56",
        )
        # Recorded in entry-date order: a backdated entry typed
        # after a later closed entry for the same entrant is
        # refused (2fd484f7), so CE-3953C (02-02) is logged and
        # withdrawn before CE-3953B (02-03).
        self.entry(
            "CE-3953C", "02", "CO3953,10,at_most,35,ppm,Sara3953,2027-02-02 08:55"
        )
        pk = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-3953C'")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "logged twice3953"},
        )
        self.entry(
            "CE-3953B",
            "03",
            "oxygen,20.5,at_least,19.5,%,Omar3953,2027-02-03 08:55\n"
            "CO3953,20,at_most,35,ppm,Omar3953,2027-02-03 08:56",
        )
        self.entry(
            "CE-3953D", "12", "oxygen,21,at_least,19.5,%,Sara3953,2027-02-12 08:55"
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(
        self, entry_id: str, day: str, readings: str, entrants: str = "Ann3953"
    ) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": f"CS-3953-{day}",
                "space": "Tank 43953",
                "entrants": entrants,
                "attendant": "Cara3953",
                "entry_supervisor": "Dan3953",
                "entered_at": f"2027-02-{day} 09:00",
                "rescue": "rescue team on call",
                "readings": readings,
                "notes": "",
            },
        )
        pk = self.sql(f"SELECT id FROM confined_entries WHERE entry_id='{entry_id}'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {
                "form": "exit",
                "exited_at": f"2027-02-{day} 10:00",
                "actor": "Cara3953",
            },
        )

    def test_board_at_entered_date(self) -> None:
        body = self.get_ok(f"/air-tester-board?asof={ASOF}")
        self.assertIn("Air tester board", body)
        self.assertIn("air testers: 3", body)
        self.assertIn("live readings: 4", body)
        self.assertIn("entries covered: 2", body)
        self.assertIn("withdrawn-entry readings: 1", body)
        self.assertIn("tested after as-of: 1", body)
        self.assertIn(
            "2 readings · 1 entries · 2 substances · 1 at_least · 1 at_most", body
        )
        self.assertIn("50.00%", body)
        self.assertIn("undefined", body)
        self.assertIn("none tested", body)
        self.assertIn("smallest margin 1.4", body)
        self.assertIn("smallest margin 1.0", body)
        self.assertIn("H2S3953 5 ppm at_most 10", body)
        self.assertIn("CO3953 20 ppm at_most 35", body)
        self.assertIn("CE-3953A", body)
        self.assertIn("CE-3953B", body)
        self.assertIn("Sara3953", body)
        self.assertIn("=Mona3953 &lt;x&gt;", body)
        self.assertNotIn("=Mona3953 <x>", body)

    def test_csv_and_edges_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/air-tester-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=Mona3953 <x>", flat)
        early = self.get_ok("/air-tester-board?asof=2027-01-31")
        self.assertIn("live readings: 0", early)
        self.assertIn("undefined", early)
        self.assertIn("tested after as-of: 6", early)
        plain = self.get_ok("/air-tester-board")
        self.assertIn("no date is assumed", plain)
        self.assertIn("undefined", plain)
        bad = self.get_ok("/air-tester-board?asof=nope")
        self.assertIn("not a valid", bad)
        self.assertNotIn("live readings: 4", bad)
        refused = self.get_ok("/air-tester-board.csv")
        self.assertIn("asof is empty", refused)
        self.entry(
            "CE-3953E",
            "05",
            "oxygen,20.1,at_least,19.5,%,Sara3953,2027-02-05 08:55",
            entrants="Ben3953",
        )
        moved = self.get_ok(f"/air-tester-board?asof={ASOF}")
        self.assertIn("live readings: 5", moved)
        self.assertIn("1 readings · 1 entries · 1 substances", moved)
        self.assertIn("20.00%", moved)
        self.assertIn("smallest margin 0.6", moved)


if __name__ == "__main__":
    unittest.main()
