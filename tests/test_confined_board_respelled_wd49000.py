"""Confined board counts a respelled attendant/space once (wd49000).

Hand calculation first (today 2027-01-11): permit CS-49000
08:00-16:00. CE-49000 space "Tank 49000", entrants
"Ann 49000;Bob49000", attendant "Sara 49000", entered 09:00, open.
CE-49000B space "tank  49000" (same space respelled), entrant
Omar49000, attendant "sara  49000" (same attendant respelled),
entered 09:30, open. Board: people inside 3, open entries 2,
inside now 2, attendants on duty 1, spaces occupied 1; board CSV
entrant_count 2 + 1 = 3. CE-49000C space "Tank 549000", entrant
Layla49000, attendant Nadia49000, entered 10:00, open: people
inside 4, open 3, attendants on duty 2, spaces occupied 2; CSV
entrant_count 2 + 1 + 1 = 4.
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


class ConfinedBoardRespelledWd49000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined49000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm49000",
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
            "Ann49000,Ann 49000,Fitter,Tank Farm49000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob49000,Bob49000,Fitter,Tank Farm49000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster49000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-49000",
                "type": "confined_space",
                "site": "Tank Farm49000",
                "location": "Tank 49000",
                "company_id": "OWN",
                "issued_by": "Dana49000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann49000;Bob49000",
                "controls": "attendant Sara 49000; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok("/confined-entries", self.entry())

    def tearDown(self) -> None:
        os.unlink(self.db)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-49000",
            "permit_id": "CS-49000",
            "space": "Tank 49000",
            "entrants": "Ann 49000;Bob49000",
            "attendant": "Sara 49000",
            "entry_supervisor": "Dana49000",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team49000, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve49000,2027-01-11 08:55",
            "notes": "",
        }
        fields.update(over)
        return fields

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def board_csv_counts(self) -> dict[str, int]:
        text = self.get_ok("/confined-board.csv?asof=2027-01-11")
        rows = list(csv.DictReader(io.StringIO(text)))
        return {r["entry_id"]: int(r["entrant_count"]) for r in rows}

    def test_respelled_attendant_and_space_counted_once(self) -> None:
        self.post_ok(
            "/confined-entries",
            self.entry(
                entry_id="CE-49000B",
                space="tank  49000",
                entrants="Omar49000",
                attendant="sara  49000",
                entered_at="2027-01-11 09:30",
            ),
        )
        board = self.get_ok("/confined-board?asof=2027-01-11")
        self.assertIn("People inside now: 3", board)
        self.assertIn("open entries: 2", board)
        self.assertIn("inside now: 2", board)
        self.assertIn("attendants on duty: 1", board)
        self.assertIn("spaces occupied: 1", board)
        self.assertEqual(self.board_csv_counts(), {"CE-49000": 2, "CE-49000B": 1})

        # A genuinely different attendant and space stand apart.
        self.post_ok(
            "/confined-entries",
            self.entry(
                entry_id="CE-49000C",
                space="Tank 549000",
                entrants="Layla49000",
                attendant="Nadia49000",
                entered_at="2027-01-11 10:00",
            ),
        )
        board = self.get_ok("/confined-board?asof=2027-01-11")
        self.assertIn("People inside now: 4", board)
        self.assertIn("open entries: 3", board)
        self.assertIn("attendants on duty: 2", board)
        self.assertIn("spaces occupied: 2", board)
        counts = self.board_csv_counts()
        self.assertEqual(counts, {"CE-49000": 2, "CE-49000B": 1, "CE-49000C": 1})
        self.assertEqual(sum(counts.values()), 4)


if __name__ == "__main__":
    unittest.main()
