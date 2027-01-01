"""A backdated confined entry cannot overlap a closed entry.

Hand calculation first (today 2027-01-11): site Alpha1019Q7 opened
2026-12-01; confined_space permit CS1019Q7 there, 2027-01-11 06:00
to 16:00. Counts are (live, inside, closed, withdrawn).
A1019Q7 Ann1019Q7 inside, Cara1019Q7 attending, 08:00-12:00:
(1,0,1,0). B1019Q7 respelled ann1019q7 inside at 10:00, C1019Q7
naming Ann attendant at 09:00, and D1019Q7 putting Cara (A's
attendant) inside at 09:30 are each refused naming A1019Q7, because
each interval overlaps A [08:00,12:00): counts stay (1,0,1,0).
B at 12:00, the touching exit minute, stands and exits 13:00:
(2,0,2,0). G1019Q7 Omar1019Q7 14:00-15:00 then withdrawn:
(2,0,2,1). H1019Q7 Omar inside from 14:30 stands (3,1,2,1);
restoring G [14:00,15:00) over H is refused naming H1019Q7.
Withdraw H, restore G: (3,0,3,1). I1019Q7 Ann inside from 13:30
stands (4,1,3,1); reopening B [12:00,open) over I is refused
naming I1019Q7. Withdraw I, reopen B: (3,1,2,2).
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


class ConfinedBackdatedOverlapWatchdog1019Q7Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha1019Q7 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1019Q7",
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
                f"{name}1019Q7,{name}1019Q7,Fitter,Alpha1019Q7,"
                "2026-01-05,2000-01-01,F,employee,yes\n"
                for name in ("Ann", "Cara", "Dan", "Eve", "Omar")
            )
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1019q7.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(5,)])
        self.post_ok("/companies", {"name": "OWN1019Q7", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS1019Q7",
                "type": "confined_space",
                "site": "Alpha1019Q7",
                "location": "Tank CS1019Q7",
                "company_id": "OWN1019Q7",
                "issued_by": "Dan1019Q7",
                "starts_at": "2027-01-11T06:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann1019Q7",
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

    def entry(self, entry_id: str, entrant: str, attendant: str, entered: str) -> str:
        _status, _h, body = self.c.post(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": "CS1019Q7",
                "space": "Tank CS1019Q7",
                "entrants": entrant,
                "attendant": attendant,
                "entry_supervisor": "Dan1019Q7",
                "entered_at": f"2027-01-11 {entered}",
                "rescue": "Rescue team1019Q7, radio channel 3",
                "readings": (
                    f"oxygen,20.9,at_least,19.5,%,Dan1019Q7,2027-01-11 {entered}"
                ),
                "notes": "",
            },
        )
        return body

    def counts(self) -> tuple[int, int, int, int]:
        live, inside, closed, withdrawn = self.sql(
            "SELECT SUM(CASE WHEN withdrawn=0 THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN withdrawn=0 AND exited_at='' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN withdrawn=0 AND exited_at<>'' THEN 1 ELSE 0 END), "
            "SUM(CASE WHEN withdrawn=1 THEN 1 ELSE 0 END) "
            "FROM confined_entries"
        )[0]
        return (
            int(live or 0),
            int(inside or 0),
            int(closed or 0),
            int(withdrawn or 0),
        )

    def act(self, entry_id: str, form: str, **extra: str) -> str:
        pk = self.sql(f"SELECT id FROM confined_entries WHERE entry_id='{entry_id}'")[
            0
        ][0]
        return self.post_ok(
            f"/confined-entries/{pk}", {"form": form, "reason": "paper log", **extra}
        )

    def exit_entry(self, entry_id: str, at: str) -> None:
        pk = self.sql(f"SELECT id FROM confined_entries WHERE entry_id='{entry_id}'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {
                "form": "exit",
                "exited_at": f"2027-01-11 {at}",
                "actor": "Cara1019Q7",
            },
        )

    def test_backdated_entry_overlapping_closed_entry_is_refused(self) -> None:
        self.entry("A1019Q7", "Ann1019Q7", "Cara1019Q7", "08:00")
        self.exit_entry("A1019Q7", "12:00")
        self.assertEqual(self.counts(), (1, 0, 1, 0))

        body = self.entry("B1019Q7", "ann1019q7", "Eve1019Q7", "10:00")
        self.assertIn("A1019Q7", body)
        self.assertIn("2027-01-11 08:00", body)
        self.assertIn("2027-01-11 12:00", body)
        self.assertEqual(self.counts(), (1, 0, 1, 0))

        body = self.entry("C1019Q7", "Eve1019Q7", "Ann1019Q7", "09:00")
        self.assertIn("A1019Q7", body)
        self.assertEqual(self.counts(), (1, 0, 1, 0))

        body = self.entry("D1019Q7", "Cara1019Q7", "Eve1019Q7", "09:30")
        self.assertIn("A1019Q7", body)
        self.assertEqual(self.counts(), (1, 0, 1, 0))

        self.entry("B1019Q7", "Ann1019Q7", "Eve1019Q7", "12:00")
        self.assertEqual(self.counts(), (2, 1, 1, 0))
        self.exit_entry("B1019Q7", "13:00")
        self.assertEqual(self.counts(), (2, 0, 2, 0))

        self.entry("G1019Q7", "Omar1019Q7", "Eve1019Q7", "14:00")
        self.exit_entry("G1019Q7", "15:00")
        self.act("G1019Q7", "withdraw")
        self.assertEqual(self.counts(), (2, 0, 2, 1))

        self.entry("H1019Q7", "Omar1019Q7", "Cara1019Q7", "14:30")
        self.assertEqual(self.counts(), (3, 1, 2, 1))
        body = self.act("G1019Q7", "restore")
        self.assertIn("H1019Q7", body)
        self.assertEqual(self.counts(), (3, 1, 2, 1))

        self.act("H1019Q7", "withdraw")
        self.act("G1019Q7", "restore")
        self.assertEqual(self.counts(), (3, 0, 3, 1))

        self.entry("I1019Q7", "Ann1019Q7", "Eve1019Q7", "13:30")
        self.assertEqual(self.counts(), (4, 1, 3, 1))
        body = self.act("B1019Q7", "reopen")
        self.assertIn("I1019Q7", body)
        self.assertEqual(self.counts(), (4, 1, 3, 1))

        self.act("I1019Q7", "withdraw")
        self.act("B1019Q7", "reopen")
        self.assertEqual(self.counts(), (3, 1, 2, 2))


if __name__ == "__main__":
    unittest.main()
