"""Confined board counts a respelled attendant and space once.

Hand calculation first (today 2027-01-11): permit CS-48100
08:00-16:00. CE-48100 entered 09:00, space "Tank 48100", entrants
"Ann 48100;Bob48100" (inside 2), attendant "Sara 48100".
CE-48100B entered 09:30, space "tank  48100" (same space respelled),
entrant Omar48100, attendant "sara  48100" (same attendant
respelled). Board: people inside now 3, open entries 2, inside
now 2, attendants on duty 1, spaces occupied 1. Board CSV
entrant_count rows 2 and 1 sum to 3, the people-inside total.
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


class ConfinedBoardRespelledWd48100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined48100 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm48100",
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
            "Ann48100,Ann 48100,Fitter,Tank Farm48100,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob48100,Bob48100,Fitter,Tank Farm48100,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster48100.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-48100",
                "type": "confined_space",
                "site": "Tank Farm48100",
                "location": "Tank 448100",
                "company_id": "OWN",
                "issued_by": "Dana48100",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann48100;Bob48100",
                "controls": "attendant Sara 48100; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok("/confined-entries", self.entry())

    def tearDown(self) -> None:
        os.unlink(self.db)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-48100",
            "permit_id": "CS-48100",
            "space": "Tank 48100",
            "entrants": "Ann 48100;Bob48100",
            "attendant": "Sara 48100",
            "entry_supervisor": "Dana48100",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team48100, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve48100,2027-01-11 08:55",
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

    def entries(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT entry_id, entrants, attendant FROM confined_entries ORDER BY id"
        )

    def test_board_counts_respelled_attendant_and_space_once(self) -> None:
        status, _h, _b = self.c.post(
            "/confined-entries",
            self.entry(
                entry_id="CE-48100B",
                space="tank  48100",
                entrants="Omar48100",
                attendant="sara  48100",
                entered_at="2027-01-11 09:30",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        board = self.get_ok("/confined-board")
        self.assertIn("People inside now: 3", board)
        self.assertIn("open entries: 2", board)
        self.assertIn("inside now: 2", board)
        self.assertIn("attendants on duty: 1", board)
        self.assertIn("spaces occupied: 1", board)
        _s, _h, text = self.c.request("GET", "/confined-board.csv")
        rows = list(csv.DictReader(io.StringIO(str(text))))
        counts = {r["entry_id"]: int(r["entrant_count"]) for r in rows}
        self.assertEqual(counts, {"CE-48100": 2, "CE-48100B": 1})
        self.assertEqual(sum(counts.values()), 3)


if __name__ == "__main__":
    unittest.main()
