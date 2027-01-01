"""Readings board: atmospheric readings per substance at a date.

Hand calculation first (today 2027-02-12, so the
2027-02-12 entry has happened; README, Confined-space entries: the
permit names atmospheric test results with tester names and
times, 1926.1206; limits are entered per reading, the program
holds none of its own and preselects none; a reading beyond its
entered limit refuses the entry, so stored readings are within
their entered limits).

Entries through the confined-entries screen:
- CE-3727A 2027-02-01: oxygen 20.9 at_least 19.5 % (margin 1.4),
  =H2S3727 <x> 5 at_most 10 ppm (margin 5), tester Eve3727.
- CE-3727B 2027-02-03: oxygen 20.5 at_least 19.5 % (margin 1.0),
  CO3727 20 at_most 35 ppm (margin 15).
- CE-3727C 2027-02-02: CO3727 10 at_most 35 ppm, then the entry
  is withdrawn on its screen, so its reading is apart.
- CE-3727D 2027-02-12: oxygen 21 at_least 19.5 %, after as-of,
  entrant Beth3727 (entries are logged in date order, and a
  backdated entry for a person already recorded inside on a
  later entry is refused, so the 2027-02-05 entry below for
  Ann3727 is not the same person as this later one).

Read as of 2027-02-10: substances 3, readings 4, entries
covered 2, withdrawn-entry readings 1, tested after as-of 1.
- oxygen: readings 2, entries 2, at_least 2, at_most 0,
  share 2/4 = 50.00%, smallest margin 1.0, latest 20.5 on
  2027-02-03 in CE-3727B.
- =H2S3727 <x>: readings 1, share 25.00%, margin 5.
- CO3727: readings 1, share 25.00%, margin 15.
As of 2027-01-31: readings 0, share undefined, after 6
(all six readings, the withdrawn one among them). CSV
header + 3 rows, asof in every row,
formula substance escaped. Recording CE-3727E on 2027-02-05
with oxygen 20.1 (margin 0.6) on the entry screen moves the
board: readings 5, oxygen 3, share 60.00%, margin 0.6.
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


class ReadingsBoard3727Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 2, 12)))
        self.post_ok(
            "/settings",
            {"company_name": "Board3727 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm3727",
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
            "Ann3727,Ann3727,Fitter,Tank Farm3727,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster3727.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(1,)])
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        for day in ("01", "02", "03", "05", "12"):
            self.post_ok(
                "/permits",
                {
                    "permit_id": f"CS-3727-{day}",
                    "type": "confined_space",
                    "site": "Tank Farm3727",
                    "location": "Tank 43727",
                    "company_id": "OWN",
                    "issued_by": "Dan3727",
                    "starts_at": f"2027-02-{day}T08:00",
                    "ends_at": f"2027-02-{day}T16:00",
                    "workers": "Ann3727",
                    "controls": "attendant Cara3727; rescue team on call",
                    "work_ended_at": "",
                },
            )
        self.entry(
            "CE-3727A",
            "01",
            "oxygen,20.9,at_least,19.5,%,Eve3727,2027-02-01 08:55\n"
            "=H2S3727 <x>,5,at_most,10,ppm,Eve3727,2027-02-01 08:56",
        )
        self.entry(
            "CE-3727C", "02", "CO3727,10,at_most,35,ppm,Eve3727,2027-02-02 08:55"
        )
        self.entry(
            "CE-3727B",
            "03",
            "oxygen,20.5,at_least,19.5,%,Eve3727,2027-02-03 08:55\n"
            "CO3727,20,at_most,35,ppm,Eve3727,2027-02-03 08:56",
        )
        pk = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-3727C'")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "logged twice3727"},
        )
        self.entry(
            "CE-3727D",
            "12",
            "oxygen,21,at_least,19.5,%,Eve3727,2027-02-12 08:55",
            entrant="Beth3727",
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
        self, entry_id: str, day: str, readings: str, entrant: str = "Ann3727"
    ) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": f"CS-3727-{day}",
                "space": "Tank 43727",
                "entrants": entrant,
                "attendant": "Cara3727",
                "entry_supervisor": "Dan3727",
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
                "actor": "Cara3727",
            },
        )

    def test_board_at_entered_date(self) -> None:
        body = self.get_ok(f"/readings-board?asof={ASOF}")
        self.assertIn("Readings board", body)
        self.assertIn("substances: 3", body)
        self.assertIn("readings: 4", body)
        self.assertIn("entries covered: 2", body)
        self.assertIn("withdrawn-entry readings: 1", body)
        self.assertIn("tested after as-of: 1", body)
        self.assertIn("oxygen", body)
        self.assertIn("2 readings · 2 entries · 2 at_least · 0 at_most", body)
        self.assertIn("50.00%", body)
        self.assertIn("25.00%", body)
        self.assertIn("smallest margin 1.0", body)
        self.assertIn("20.5 % at_least 19.5", body)
        self.assertIn("CE-3727B", body)
        self.assertIn("=H2S3727 &lt;x&gt;", body)
        self.assertNotIn("=H2S3727 <x>", body)

    def test_csv_and_edges_and_screen_move(self) -> None:
        status, _h, body = self.c.request("GET", f"/readings-board.csv?asof={ASOF}")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(row[0] == ASOF for row in rows[1:]))
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=H2S3727 <x>", flat)
        early = self.get_ok("/readings-board?asof=2027-01-31")
        self.assertIn("readings: 0", early)
        self.assertIn("undefined", early)
        self.assertIn("tested after as-of: 6", early)
        plain = self.get_ok("/readings-board")
        self.assertIn("no date is assumed", plain)
        self.assertIn("undefined", plain)
        bad = self.get_ok("/readings-board?asof=nope")
        self.assertIn("not a valid", bad)
        self.assertNotIn("readings: 4", bad)
        refused = self.get_ok("/readings-board.csv")
        self.assertIn("asof is empty", refused)
        self.entry(
            "CE-3727E", "05", "oxygen,20.1,at_least,19.5,%,Eve3727,2027-02-05 08:55"
        )
        moved = self.get_ok(f"/readings-board?asof={ASOF}")
        self.assertIn("readings: 5", moved)
        self.assertIn("3 readings · 3 entries", moved)
        self.assertIn("60.00%", moved)
        self.assertIn("smallest margin 0.6", moved)


if __name__ == "__main__":
    unittest.main()
