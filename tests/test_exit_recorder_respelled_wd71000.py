"""Exit recorder board counts a respelled recorder once (wd71000).

Hand calculation first (today 2027-01-11):
- Permit CS-71000 at Tank Farm71000, 2027-01-11 08:00-16:00.
- CE-71000: space "Tank 71000", entrant "Ann 71000",
  attendant "Sara 71000", supervisor "Dana 71000", entered
  09:00, exit recorded 10:00 by "Mona 71000".
- CE-71000B: space "tank  71000", entrant "ann  71000",
  attendant "sara  71000", supervisor "dana  71000" (the same
  space, entrant, attendant and supervisor respelled), entered
  11:00, exit recorded 12:00 by "mona  71000" (the same
  recorder respelled).
- CE-71000C: space "Silo 71000", entrant Omar71000, attendant
  "Sara 71000", supervisor "Dana 71000", entered 13:00, exit
  recorded 14:00 by Omar71000.
- Exit recorder board as of 2027-01-11: exit recorders 2,
  live exits 3, within window 3, after permit end 0,
  withdrawn 0, after as-of 0, within-window share 100.00%.
  Mona 71000 (first recorded spelling): 2 live exits, 2 within
  window, 1 space, 1 site, 1 attendant, 1 supervisor,
  1 entrant, share 100.00%, latest CE-71000B on 2027-01-11,
  0 days before. Omar71000: 1 live exit, 1 space, 1 entrant,
  latest CE-71000C. Board CSV: header + 2 rows, live exits
  sum to 3.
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


class ExitRecorderRespelledWd71000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Exit71000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm71000",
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
            "Ann71000,Ann 71000,Fitter,Tank Farm71000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster71000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-71000",
                "type": "confined_space",
                "site": "Tank Farm71000",
                "location": "Tank 71000",
                "company_id": "OWN",
                "issued_by": "Dana 71000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann71000",
                "controls": "attendant Sara 71000; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.entry_exit("CE-71000", "09:00", "10:00", "Mona 71000")
        self.entry_exit(
            "CE-71000B",
            "11:00",
            "12:00",
            "mona  71000",
            space="tank  71000",
            entrants="ann  71000",
            attendant="sara  71000",
            supervisor="dana  71000",
        )
        self.entry_exit(
            "CE-71000C",
            "13:00",
            "14:00",
            "Omar71000",
            space="Silo 71000",
            entrants="Omar71000",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def entry_exit(
        self,
        entry_id: str,
        entered: str,
        exited: str,
        recorder: str,
        space: str = "Tank 71000",
        entrants: str = "Ann 71000",
        attendant: str = "Sara 71000",
        supervisor: str = "Dana 71000",
    ) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": "CS-71000",
                "space": space,
                "entrants": entrants,
                "attendant": attendant,
                "entry_supervisor": supervisor,
                "entered_at": f"2027-01-11 {entered}",
                "rescue": "Rescue team71000, radio channel 3",
                "readings": (
                    "Oxygen 71000,20.9,at_least,19.5,%,Mona 71000,2027-01-11 08:55"
                ),
                "notes": "",
            },
        )
        pk = self.sql("SELECT MAX(id) FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {
                "form": "exit",
                "exited_at": f"2027-01-11 {exited}",
                "actor": recorder,
            },
        )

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

    def test_respelled_recorder_counted_once(self) -> None:
        board = self.get_ok("/exit-recorder-board?asof=2027-01-11")
        self.assertIn("exit recorders: 2", board)
        self.assertIn("live exits: 3", board)
        self.assertIn("within window: 3", board)
        self.assertIn("after permit end: 0", board)
        self.assertIn("within-window share: 100.00%", board)
        self.assertIn("Mona 71000", board)
        self.assertIn(
            "2 live exits · 2 within window · 0 after permit end · "
            "0 withdrawn · 0 after as-of · 1 spaces · 1 sites · "
            "1 attendants · 1 supervisors · 1 entrants",
            board,
        )
        self.assertIn("CE-71000B on 2027-01-11, 0 days before", board)
        self.assertIn("CE-71000C on 2027-01-11, 0 days before", board)
        rows = list(
            csv.DictReader(
                io.StringIO(self.get_ok("/exit-recorder-board.csv?asof=2027-01-11"))
            )
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(int(r["live_exits"]) for r in rows), 3)
        mona = [r for r in rows if r["exit_recorder"] == "Mona 71000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0]["live_exits"], "2")
        self.assertEqual(mona[0]["spaces"], "1")
        self.assertEqual(mona[0]["attendants"], "1")
        self.assertEqual(mona[0]["supervisors"], "1")
        self.assertEqual(mona[0]["entrants"], "1")
        self.assertEqual(mona[0]["latest_entry"], "CE-71000B")


if __name__ == "__main__":
    unittest.main()
