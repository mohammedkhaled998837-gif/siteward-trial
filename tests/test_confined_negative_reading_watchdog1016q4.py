"""A negative confined-space reading or limit cannot clear an entry.

Hand calculation first (today 2027-01-11): site Alpha1016Q4 opened
2026-12-01; confined_space permit CS1016Q4 there, 2027-01-11 08:00
to 16:00. Entry E1016Q4 (Ann1016Q4 inside, Cara1016Q4 attending,
Dan1016Q4 supervisor) entered 09:00 with oxygen 5.0 at_least -19.5 %
tested 08:55 is refused naming oxygen and -19.5: entries 0, inside
0, readings 0. The same entry with H2S -5 at_most 10 ppm is refused
naming H2S and -5: still 0/0. Control with oxygen 20.9 at_least
19.5 % and H2S 0 at_most 10 ppm stands: entries 1, inside 1,
readings 2; exit 10:00 leaves inside 0, closed 1. A second entry
entered 11:00 with H2S 0 at_most 0 ppm stands (zero is not
negative): entries 2, inside 1; exit 11:30 leaves inside 0,
closed 2.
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


class ConfinedNegativeReadingWatchdog1016Q4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha1016Q4 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1016Q4",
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
                f"{name}1016Q4,{name}1016Q4,Fitter,Alpha1016Q4,"
                "2026-01-05,2000-01-01,F,employee,yes\n"
                for name in ("Ann", "Cara", "Dan", "Eve")
            )
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1016q4.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(4,)])
        self.post_ok("/companies", {"name": "OWN1016Q4", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS1016Q4",
                "type": "confined_space",
                "site": "Alpha1016Q4",
                "location": "Tank CS1016Q4",
                "company_id": "OWN1016Q4",
                "issued_by": "Dan1016Q4",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann1016Q4",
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

    def entry(self, entry_id: str, entered: str, readings: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": "CS1016Q4",
                "space": "Tank CS1016Q4",
                "entrants": "Ann1016Q4",
                "attendant": "Cara1016Q4",
                "entry_supervisor": "Dan1016Q4",
                "entered_at": f"2027-01-11 {entered}",
                "rescue": "Rescue team1016Q4, radio channel 3",
                "readings": readings,
                "notes": "",
            },
        )
        return status, body

    def counts(self) -> tuple[int, int, int, int]:
        live, inside, closed = self.sql(
            "SELECT COUNT(*), "
            "SUM(CASE WHEN exited_at='' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN exited_at<>'' THEN 1 ELSE 0 END) "
            "FROM confined_entries WHERE withdrawn=0"
        )[0]
        readings = self.sql("SELECT COUNT(*) FROM confined_readings")[0][0]
        return int(live), int(inside or 0), int(closed or 0), int(readings)

    def exit_entry(self, entry_id: str, at: str) -> None:
        pk = self.sql(f"SELECT id FROM confined_entries WHERE entry_id='{entry_id}'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": f"2027-01-11 {at}", "actor": "Cara1016Q4"},
        )

    def test_negative_reading_or_limit_is_refused(self) -> None:
        _status, body = self.entry(
            "E1016Q4",
            "09:00",
            "oxygen,5.0,at_least,-19.5,%,Eve1016Q4,2027-01-11 08:55",
        )
        self.assertIn("oxygen", body)
        self.assertIn("-19.5", body)
        self.assertIn("negative", body)
        self.assertEqual(self.counts(), (0, 0, 0, 0))

        _status, body = self.entry(
            "E1016Q4",
            "09:00",
            "H2S,-5,at_most,10,ppm,Eve1016Q4,2027-01-11 08:55",
        )
        self.assertIn("H2S", body)
        self.assertIn("-5", body)
        self.assertIn("negative", body)
        self.assertEqual(self.counts(), (0, 0, 0, 0))

        self.entry(
            "E1016Q4",
            "09:00",
            "oxygen,20.9,at_least,19.5,%,Eve1016Q4,2027-01-11 08:55\n"
            "H2S,0,at_most,10,ppm,Eve1016Q4,2027-01-11 08:55",
        )
        self.assertEqual(self.counts(), (1, 1, 0, 2))
        self.exit_entry("E1016Q4", "10:00")
        self.assertEqual(self.counts(), (1, 0, 1, 2))

        self.entry(
            "E1016Q4B",
            "11:00",
            "H2S,0,at_most,0,ppm,Eve1016Q4,2027-01-11 10:55",
        )
        self.assertEqual(self.counts(), (2, 1, 1, 3))
        self.exit_entry("E1016Q4B", "11:30")
        self.assertEqual(self.counts(), (2, 0, 2, 3))


if __name__ == "__main__":
    unittest.main()
