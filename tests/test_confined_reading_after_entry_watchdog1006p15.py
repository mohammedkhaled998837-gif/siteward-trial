"""A confined reading tested after entry cannot clear that entry.

Hand calculation first (today 2027-01-11): site Alpha1006P15 opened
2026-12-01; confined_space permit CS1006P15 there, 2027-01-11 08:00
to 16:00. Entry E1006P15 (Ann1006P15 inside, Cara1006P15 attending,
Dan1006P15 supervisor) entered 09:00 with an oxygen reading tested
10:00 is refused naming oxygen, 10:00 and 09:00: entries stored 0,
inside 0. The same entry with the reading tested 09:00, the entry
minute itself, stands: entries 1, inside 1. Exit 10:30 leaves
inside 0, closed 1. A second entry entered 11:00 tested 10:55
stands (inside 1) and exits 11:30 (inside 0, closed 2).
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


class ConfinedReadingAfterEntryWatchdog1006P15Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha1006P15 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1006P15",
                "street_address": "9 Dock Rd",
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
            + "".join(
                f"{name}1006P15,{name}1006P15,Fitter,Alpha1006P15,"
                "2026-01-05,2000-01-01,F,employee,yes\n"
                for name in ("Ann", "Cara", "Dan", "Eve")
            )
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1006p15.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(4,)])
        self.post_ok("/companies", {"name": "OWN1006P15", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS1006P15",
                "type": "confined_space",
                "site": "Alpha1006P15",
                "location": "Tank CS1006P15",
                "company_id": "OWN1006P15",
                "issued_by": "Dan1006P15",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann1006P15",
                "controls": "attendant outside; rescue team on call",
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
        return body

    def entry(self, entry_id: str, entered: str, tested: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": "CS1006P15",
                "space": "Tank CS1006P15",
                "entrants": "Ann1006P15",
                "attendant": "Cara1006P15",
                "entry_supervisor": "Dan1006P15",
                "entered_at": f"2027-01-11 {entered}",
                "rescue": "Rescue team1006P15, radio channel 3",
                "readings": (
                    f"oxygen,20.9,at_least,19.5,%,Eve1006P15,2027-01-11 {tested}"
                ),
                "notes": "",
            },
        )
        return status, body

    def counts(self) -> tuple[int, int, int]:
        live, inside, closed = self.sql(
            "SELECT COUNT(*), "
            "SUM(CASE WHEN exited_at='' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN exited_at<>'' THEN 1 ELSE 0 END) "
            "FROM confined_entries WHERE withdrawn=0"
        )[0]
        return int(live), int(inside or 0), int(closed or 0)

    def exit_entry(self, entry_id: str, at: str) -> None:
        pk = self.sql(f"SELECT id FROM confined_entries WHERE entry_id='{entry_id}'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": f"2027-01-11 {at}", "actor": "Cara1006P15"},
        )

    def test_reading_tested_after_entry_is_refused(self) -> None:
        _status, body = self.entry("E1006P15", "09:00", "10:00")
        self.assertIn("oxygen", body)
        self.assertIn("2027-01-11 10:00", body)
        self.assertIn("2027-01-11 09:00", body)
        self.assertEqual(self.counts(), (0, 0, 0))

        self.entry("E1006P15", "09:00", "09:00")
        self.assertEqual(self.counts(), (1, 1, 0))
        self.exit_entry("E1006P15", "10:30")
        self.assertEqual(self.counts(), (1, 0, 1))

        self.entry("E1006P15B", "11:00", "10:55")
        self.assertEqual(self.counts(), (2, 1, 1))
        self.exit_entry("E1006P15B", "11:30")
        self.assertEqual(self.counts(), (2, 0, 2))


if __name__ == "__main__":
    unittest.main()
