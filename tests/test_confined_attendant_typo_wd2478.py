"""Confined entry attendant typo corrected after exit.

Hand calculation first (today 2027-01-11): entry CE-2478,
entrants Ann2478;Bob2478 = 2, attendant written Caraa2478
(correct Cara2478), in 08:00 out 10:00. Correcting the
attendant name with a reason leaves closed status, times and
entrants standing; old name and reason stay named; CSV reads
Cara2478. Blank, same name and no reason are refused.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ConfinedAttendantTypoWd2478Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined2478 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm2478",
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
            "Ann2478,Ann2478,Fitter,Tank Farm2478,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob2478,Bob2478,Fitter,Tank Farm2478,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster2478.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-2478",
                "type": "confined_space",
                "site": "Tank Farm2478",
                "location": "Tank 42478",
                "company_id": "OWN",
                "issued_by": "Dana2478",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann2478;Bob2478",
                "controls": "attendant Cara2478; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-2478",
                "permit_id": "CS-2478",
                "space": "Tank 42478",
                "entrants": "Ann2478;Bob2478",
                "attendant": "Caraa2478",
                "entry_supervisor": "Dana2478",
                "entered_at": "2027-01-11 08:00",
                "rescue": "Rescue team2478, radio channel 3",
                "readings": ("oxygen,20.9,at_least,19.5,%,Eve2478,2027-01-11 07:55"),
                "notes": "",
            },
        )
        self.post_ok(
            "/confined-entries/1",
            {
                "form": "exit",
                "exited_at": "2027-01-11 10:00",
                "actor": "Dana2478",
            },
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def correct(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "correct_attendant",
            "attendant": "Cara2478",
            "reason": "name misspelled on the entry log",
            "actor": "Dana2478",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/confined-entries/1", fields)
        return status, str(body)

    def test_attendant_typo_corrected_closed_stands(self) -> None:
        for over, needle in (
            ({"attendant": ""}, "attendant is empty"),
            ({"attendant": "Caraa2478"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertEqual(
                self.sql("SELECT attendant FROM confined_entries"),
                [("Caraa2478",)],
            )
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/confined-entries/1")
        self.assertIn("attendant Cara2478", page)
        self.assertIn("Caraa2478", page)
        self.assertIn("name misspelled on the entry log", page)
        self.assertIn("2027-01-11 08:00", page)
        self.assertIn("2027-01-11 10:00", page)
        self.assertIn("Ann2478;Bob2478", page)
        self.assertEqual(
            self.sql(
                "SELECT attendant, entered_at, exited_at, withdrawn "
                "FROM confined_entries"
            ),
            [("Cara2478", "2027-01-11 08:00", "2027-01-11 10:00", 0)],
        )
        self.assertIn("Cara2478", self.get_ok("/confined-entries.csv"))


if __name__ == "__main__":
    unittest.main()
