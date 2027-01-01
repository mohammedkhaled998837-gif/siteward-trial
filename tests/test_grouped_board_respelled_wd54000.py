"""Grouped boards count a respelled name once (wd54000).

Hand calculation first (today 2027-01-11):
- CE-54000 reading: "Oxygen 54000" 20.9 at_least 19.5 % by
  "Mona 54000" 08:55 (margin 1.4).
- CE-54000B readings: "oxygen  54000" 20.5 at_least 19.5 % by
  "mona  54000" 09:25 (same substance and tester respelled,
  margin 1.0); "CO54000" 20 at_most 35 ppm by Omar54000.
- Air tester board: testers 2, live readings 3, entries 2.
  Mona 54000: 2 readings, 2 entries, 1 substance, share 66.67%,
  smallest margin 1.0. Omar54000: 1 reading, share 33.33%.
  CSV 2 rows, readings sum to 3.
- Readings board: substances 2, readings 3; Oxygen 54000
  2 readings, share 66.67%; CO54000 1 reading.
- Observations: "Mona 54000" open 2027-01-08 Rail54000;
  "mona  54000" 2027-01-09 Gate54000 then closed; Omar54000
  open 2027-01-10. Observer board: observers 2, live 3, open 2,
  closed 1, closed share 33.33%. Mona 54000: live 2, open 1,
  closed 1, closed share 50.00%, oldest Rail54000, 3 days.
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


class GroupedBoardRespelledWd54000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Grouped54000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm54000",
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
            "Ann54000,Ann 54000,Fitter,Tank Farm54000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster54000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-54000",
                "type": "confined_space",
                "site": "Tank Farm54000",
                "location": "Tank 54000",
                "company_id": "OWN",
                "issued_by": "Dana54000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann54000",
                "controls": "attendant Sara54000; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok("/confined-entries", self.entry())
        self.post_ok(
            "/confined-entries",
            self.entry(
                entry_id="CE-54000B",
                entrants="Omar54000",
                entered_at="2027-01-11 09:30",
                readings=(
                    "oxygen  54000,20.5,at_least,19.5,%,mona  54000,"
                    "2027-01-11 09:25\n"
                    "CO54000,20,at_most,35,ppm,Omar54000,2027-01-11 09:26"
                ),
            ),
        )
        self.post_ok(
            "/inspections",
            {
                "site_id": "1",
                "inspection_date": "2027-01-08",
                "inspector": "Nadia54000",
                "area": "Area54000",
                "status": "done",
                "notes": "",
            },
        )
        round_id = self.sql("SELECT MAX(id) FROM inspections")[0][0]
        self.obs(round_id, "2027-01-08", "Mona 54000", "Rail54000")
        gate = self.obs(round_id, "2027-01-09", "mona  54000", "Gate54000")
        self.post_ok(f"/observations/{gate}/close", {"closure_note": "Fixed54000"})
        self.obs(round_id, "2027-01-10", "Omar54000", "Yard54000")

    def tearDown(self) -> None:
        os.unlink(self.db)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-54000",
            "permit_id": "CS-54000",
            "space": "Tank 54000",
            "entrants": "Ann 54000",
            "attendant": "Sara54000",
            "entry_supervisor": "Dana54000",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team54000, radio channel 3",
            "readings": (
                "Oxygen 54000,20.9,at_least,19.5,%,Mona 54000,2027-01-11 08:55"
            ),
            "notes": "",
        }
        fields.update(over)
        return fields

    def obs(self, inspection_id: int, day: str, observer: str, desc: str) -> int:
        self.post_ok(
            f"/inspections/{inspection_id}",
            {
                "form": "observation",
                "observed_date": day,
                "observer": observer,
                "location": "Gate54000",
                "severity": "high54000",
                "description": desc,
            },
        )
        return int(self.sql("SELECT MAX(id) FROM observations")[0][0])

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

    def test_respelled_tester_substance_observer_counted_once(self) -> None:
        board = self.get_ok("/air-tester-board?asof=2027-01-11")
        self.assertIn("air testers: 2", board)
        self.assertIn("live readings: 3", board)
        self.assertIn("entries covered: 2", board)
        self.assertIn("Mona 54000", board)
        self.assertIn(
            "2 readings · 2 entries · 1 substances · 2 at_least · 0 at_most",
            board,
        )
        self.assertIn("66.67%", board)
        self.assertIn("33.33%", board)
        rows = list(
            csv.DictReader(
                io.StringIO(self.get_ok("/air-tester-board.csv?asof=2027-01-11"))
            )
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(int(r["readings"]) for r in rows), 3)
        mona = [r for r in rows if r["air_tester"] == "Mona 54000"]
        self.assertEqual(len(mona), 1)
        self.assertEqual(mona[0]["readings"], "2")
        self.assertEqual(mona[0]["substances"], "1")

        readings = self.get_ok("/readings-board?asof=2027-01-11")
        self.assertIn("substances: 2", readings)
        self.assertIn("readings: 3", readings)
        self.assertIn("Oxygen 54000", readings)
        self.assertIn("2 readings · 2 entries · 2 at_least · 0 at_most", readings)

        observers = self.get_ok("/observer-board?asof=2027-01-11")
        self.assertIn("observers: 2", observers)
        self.assertIn("live: 3", observers)
        self.assertIn("open: 2", observers)
        self.assertIn("closed: 1", observers)
        self.assertIn("closed share: 33.33%", observers)
        self.assertIn("2 live · 1 open · 1 closed · 1 sites", observers)
        self.assertIn("50.00%", observers)
        self.assertIn("Rail54000 since 2027-01-08, 3 days", observers)
