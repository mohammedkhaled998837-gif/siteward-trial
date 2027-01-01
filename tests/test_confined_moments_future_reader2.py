"""Confined-space entry and exit moments after today are refused.

Hand expectation first (today 2027-01-11, month closing): an entry
typed as entered 2027-01-12 09:00 -- tomorrow, the usual one-day
typo, inside a permit window running to 2027-01-12 16:00 -- has
not happened yet, so Ann and Bob must not count as inside now
today. It is refused naming entered_at and today, nothing saved.
The same entry entered today 2027-01-11 09:00 records once, inside
now 2, open entries 1. An exit typed 2027-01-12 10:30 is likewise
refused naming exited_at and today, and the entry stays open with
2 inside; exit today 2027-01-11 10:30 records, inside now 0.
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

ENTRY = {
    "entry_id": "CE-R2C",
    "permit_id": "CS-R2C",
    "space": "Tank 4",
    "entrants": "Ann Reader2C;Bob Reader2C",
    "attendant": "Cara Reader2C",
    "entry_supervisor": "Dan Reader2C",
    "rescue": "Rescue team, radio channel 3",
    "readings": "oxygen,20.9,at_least,19.5,%,Eve Reader2C,2027-01-11 08:55",
    "notes": "",
}


class ConfinedMomentsFutureReader2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined Reader2C Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm Reader2C",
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
            "Ann Reader2C,Ann Reader2C,Fitter,Tank Farm Reader2C,"
            "2026-01-05,2000-01-01,F,employee,yes\n"
            "Bob Reader2C,Bob Reader2C,Fitter,Tank Farm Reader2C,"
            "2026-01-05,2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster-reader2c.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-R2C",
                "type": "confined_space",
                "site": "Tank Farm Reader2C",
                "location": "Tank 4",
                "company_id": "OWN",
                "issued_by": "Dan Reader2C",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-12T16:00",
                "workers": "Ann Reader2C;Bob Reader2C",
                "controls": "attendant Cara Reader2C; rescue team on call",
                "work_ended_at": "",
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

    def test_tomorrow_entry_and_exit_refused_today_accepted(self) -> None:
        status, _h, body = self.c.post(
            "/confined-entries", dict(ENTRY, entered_at="2027-01-12 09:00")
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("entered_at", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(0,)])

        status, _h, body = self.c.post(
            "/confined-entries", dict(ENTRY, entered_at="2027-01-11 09:00")
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT entry_id, entered_at, exited_at FROM confined_entries"),
            [("CE-R2C", "2027-01-11 09:00", "")],
        )
        status, _h, body = self.c.request("GET", "/confined-entries")
        self.assertTrue(status.startswith("200"), status)
        self.assertIn("inside now: 2", body)
        self.assertIn("open entries: 1", body)

        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        status, _h, body = self.c.post(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-12 10:30", "actor": "Cara Reader2C"},
        )
        self.assertFalse(status.startswith("303"), status)
        self.assertIn("exited_at", body)
        self.assertIn("2027-01-12", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(self.sql("SELECT exited_at FROM confined_entries"), [("",)])
        status, _h, body = self.c.request("GET", "/confined-entries")
        self.assertIn("inside now: 2", body)

        status, _h, body = self.c.post(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara Reader2C"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT exited_at FROM confined_entries"),
            [("2027-01-11 10:30",)],
        )
        status, _h, body = self.c.request("GET", "/confined-entries")
        self.assertIn("inside now: 0", body)
        self.assertIn("closed entries: 1", body)


if __name__ == "__main__":
    unittest.main()
