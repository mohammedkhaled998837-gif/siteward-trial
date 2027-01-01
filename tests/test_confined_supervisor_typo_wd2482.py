"""Confined entry entry supervisor typo corrected after exit.

Hand calculation first (today 2027-01-11): entry CE-2482,
entrants Ann2482;Bob2482 = 2, attendant Cara2482, entry supervisor written Danna2482
(correct Dana2482), in 08:00 out 10:00. Correcting the
supervisor name with a reason leaves closed status, times,
entrants and attendant standing; old name and reason stay named;
CSV reads Dana2482. Blank, same name and no reason are refused.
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


class ConfinedSupervisorTypoWd2482Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined2482 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm2482",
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
            "Ann2482,Ann2482,Fitter,Tank Farm2482,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob2482,Bob2482,Fitter,Tank Farm2482,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster2482.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-2482",
                "type": "confined_space",
                "site": "Tank Farm2482",
                "location": "Tank 42482",
                "company_id": "OWN",
                "issued_by": "Dana2482",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann2482;Bob2482",
                "controls": "attendant Cara2482; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-2482",
                "permit_id": "CS-2482",
                "space": "Tank 42482",
                "entrants": "Ann2482;Bob2482",
                "attendant": "Cara2482",
                "entry_supervisor": "Danna2482",
                "entered_at": "2027-01-11 08:00",
                "rescue": "Rescue team2482, radio channel 3",
                "readings": ("oxygen,20.9,at_least,19.5,%,Eve2482,2027-01-11 07:55"),
                "notes": "",
            },
        )
        self.post_ok(
            "/confined-entries/1",
            {
                "form": "exit",
                "exited_at": "2027-01-11 10:00",
                "actor": "Dana2482",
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
            "form": "correct_supervisor",
            "entry_supervisor": "Dana2482",
            "reason": "name misspelled on the entry log",
            "actor": "Dana2482",
            "event_date": "2027-01-11",
        }
        fields.update(over)
        status, _h, body = self.c.post("/confined-entries/1", fields)
        return status, str(body)

    def test_supervisor_typo_corrected_closed_stands(self) -> None:
        for over, needle in (
            ({"entry_supervisor": ""}, "entry supervisor is empty"),
            ({"entry_supervisor": "Danna2482"}, "already"),
            ({"reason": ""}, "reason is empty"),
        ):
            _status, body = self.correct(**over)
            self.assertIn(needle, body)
            self.assertEqual(
                self.sql("SELECT entry_supervisor FROM confined_entries"),
                [("Danna2482",)],
            )
        status, _body = self.correct()
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok("/confined-entries/1")
        self.assertIn("entry supervisor Dana2482", page)
        self.assertIn("attendant Cara2482", page)
        self.assertIn("Danna2482", page)
        self.assertIn("name misspelled on the entry log", page)
        self.assertIn("2027-01-11 08:00", page)
        self.assertIn("2027-01-11 10:00", page)
        self.assertIn("Ann2482;Bob2482", page)
        self.assertEqual(
            self.sql(
                "SELECT entry_supervisor, attendant, entered_at, exited_at, withdrawn "
                "FROM confined_entries"
            ),
            [("Dana2482", "Cara2482", "2027-01-11 08:00", "2027-01-11 10:00", 0)],
        )
        self.assertIn("Dana2482", self.get_ok("/confined-entries.csv"))


if __name__ == "__main__":
    unittest.main()
