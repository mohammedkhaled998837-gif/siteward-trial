"""Attendant/supervisor boards count a respelled person once.

Hand calculation first (today 2027-01-11, permit CS-53100
08:00-16:00, site Tank Farm53100, asof 2027-01-11):
- CE-53100A space "Tank 53100", entrant Ann53100, attendant
  "Mona 53100", supervisor "Dana 53100", entered 09:00: inside.
- CE-53100B space "tank  53100", entrant Bob53100, attendant
  "mona  53100", supervisor "dana  53100", entered 10:00:
  inside, same attendant/space/supervisor respelled.
- CE-53100C space "Silo 53100", entrant Layla53100, attendant
  Omar53100, supervisor "Dana 53100", entered 11:00: inside.
Attendant board: attendants 2 (Mona + Omar), live 3, inside 3,
closed 0, closed share 0.00%. Mona row: 2 live, 2 inside,
1 spaces, 1 sites, 1 supervisors, 2 entrants, latest CE-53100B.
CSV header + 2 rows. Supervisor board: supervisors 1 (Dana,
respelled once), live 3.
"""

import csv
import io
import os
import re
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class AttendantBoardRespelledWd53100Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined53100 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm53100",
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
            "Ann53100,Ann53100,Fitter,Tank Farm53100,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob53100,Bob53100,Fitter,Tank Farm53100,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
            "Layla53100,Layla53100,Fitter,Tank Farm53100,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster53100.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-53100",
                "type": "confined_space",
                "site": "Tank Farm53100",
                "location": "Tank 53100",
                "company_id": "OWN",
                "issued_by": "Dana 53100",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann53100;Bob53100;Layla53100",
                "controls": "attendant Mona 53100; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok("/confined-entries", self.entry())
        self.post_ok(
            "/confined-entries",
            self.entry(
                entry_id="CE-53100B",
                space="tank  53100",
                entrants="Bob53100",
                attendant="mona  53100",
                entry_supervisor="dana  53100",
                entered_at="2027-01-11 10:00",
            ),
        )
        self.post_ok(
            "/confined-entries",
            self.entry(
                entry_id="CE-53100C",
                space="Silo 53100",
                entrants="Layla53100",
                attendant="Omar53100",
                entered_at="2027-01-11 11:00",
            ),
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-53100A",
            "permit_id": "CS-53100",
            "space": "Tank 53100",
            "entrants": "Ann53100",
            "attendant": "Mona 53100",
            "entry_supervisor": "Dana 53100",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team53100, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve53100,2027-01-11 08:55",
            "notes": "",
        }
        fields.update(over)
        return fields

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def test_respelled_attendant_counted_once(self) -> None:
        board = self.get_ok("/attendant-board?asof=2027-01-11")
        self.assertIn("attendants: 2", board)
        self.assertIn("live entries: 3", board)
        self.assertIn("inside now: 3", board)
        self.assertIn("closed share: 0.00%", board)
        self.assertIn("Mona 53100", board)
        self.assertIn(
            "2 live · 2 inside now · 0 open past permit end · 0 closed"
            " · 0 withdrawn · 0 after as-of · 1 spaces · 1 sites"
            " · 1 supervisors · 2 entrants",
            board,
        )
        self.assertIn("CE-53100B inside now on 2027-01-11", board)

        rows = list(
            csv.DictReader(
                io.StringIO(self.get_ok("/attendant-board.csv?asof=2027-01-11"))
            )
        )
        self.assertEqual(len(rows), 2)
        mona = [r for r in rows if r["attendant"] == "Mona 53100"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0]["live_entries"], "2")
        self.assertEqual(mona[0]["spaces"], "1")
        self.assertEqual(mona[0]["supervisors"], "1")
        self.assertEqual(mona[0]["entrants"], "2")
        self.assertEqual(mona[0]["latest_entry"], "CE-53100B")

        supervisors = self.get_ok("/entry-supervisor-board?asof=2027-01-11")
        self.assertIn("entry supervisors: 1", supervisors)
        self.assertIn("live entries: 3", supervisors)
