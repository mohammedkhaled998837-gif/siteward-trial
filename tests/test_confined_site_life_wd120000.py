"""Confined entry or exit dated outside site life refused by name.

Hand calculation first (today 2027-01-11): Alpha120000 opened
2026-12-01, Alpha120000 closed 2027-01-08, then permit CS-120000
confined_space 2027-01-07T08:00 to 2027-01-08T16:00 and entry
CE-120000 entered 2027-01-07 09:00 (Ann120000;Bob120000
inside 2) recorded inside site life.
Exit dated 2027-01-09 10:30 is after closure: refused naming
Alpha120000 and 2027-01-08, still inside 2. Exit 2027-01-08
10:30 stands: inside 0, closed 1. A new entry CE-120001 entered
2027-01-09 09:00 is inside the permit window but after site
closure: refused naming Alpha120000 and 2027-01-08, live entries
stay 1. Beta120000 opened 2027-01-05, permit CS-120002 starting
2027-01-07, entry CE-120002 entered 2027-01-09 09:00 stands
(live 2). Closing Beta120000 at 2027-01-08 would strand that
entry, so closure is refused naming CE-120002 and the permit
end 2027-01-10, Beta120000 stays open.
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


class ConfinedSiteLifeWd120000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined120000 Co", "import_date_format": "DMY"},
        )
        for name, opened in (
            ("Alpha120000", "2026-12-01"),
            ("Beta120000", "2027-01-05"),
        ):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "street_address": "1 Tank Way",
                    "city": "Springfield",
                    "state": "IL",
                    "zip": "62701",
                    "naics_code": "236220",
                    "ein_number": "123456789",
                    "size_code": "21",
                    "establishment_type": "1",
                    "opened_date": opened,
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            "Ann120000,Ann120000,Fitter,Alpha120000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob120000,Bob120000,Fitter,Alpha120000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster120000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        for permit_id, site in (("CS-120002", "Beta120000"),):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "confined_space",
                    "site": site,
                    "location": "Tank 4120000",
                    "company_id": "OWN",
                    "issued_by": "Dan120000",
                    "starts_at": "2027-01-07T08:00",
                    "ends_at": "2027-01-10T16:00",
                    "workers": "Ann120000;Bob120000",
                    "controls": "attendant Cara120000; rescue team on call",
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
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def entry(self, entry_id: str, permit_id: str, entered: str) -> dict[str, str]:
        return {
            "entry_id": entry_id,
            "permit_id": permit_id,
            "space": "Tank 4120000",
            "entrants": "Ann120000;Bob120000",
            "attendant": "Cara120000",
            "entry_supervisor": "Dan120000",
            "entered_at": entered,
            "rescue": "Rescue team120000, radio channel 3",
            "readings": (f"oxygen,20.9,at_least,19.5,%,Eve120000,{entered[:10]} 08:55"),
            "notes": "",
        }

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql("SELECT COUNT(*) FROM confined_entries WHERE NOT withdrawn")

    def test_entry_and_exit_outside_site_life_refused(self) -> None:
        # Alpha closes 2027-01-08 first: closing before a
        # standing permit ends, or with entrants still inside,
        # is refused (7d370c7c, 38c19223), so the Alpha permit
        # is recorded after closure with its window ending on
        # the closure day, and the 01-07 entry inside site life.
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished120000"},
        )
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-120000",
                "type": "confined_space",
                "site": "Alpha120000",
                "location": "Tank 4120000",
                "company_id": "OWN",
                "issued_by": "Dan120000",
                "starts_at": "2027-01-07T08:00",
                "ends_at": "2027-01-08T16:00",
                "workers": "Ann120000;Bob120000",
                "controls": "attendant Cara120000; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            self.entry("CE-120000", "CS-120000", "2027-01-07 09:00"),
        )
        self.assertEqual(self.live(), [(1,)])
        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.refused(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-09 10:30", "actor": "Cara120000"},
            "Alpha120000",
            "2027-01-08",
        )
        self.assertEqual(
            self.sql("SELECT exited_at FROM confined_entries WHERE id=1"), [("",)]
        )
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-08 10:30", "actor": "Cara120000"},
        )
        self.refused(
            "/confined-entries",
            self.entry("CE-120001", "CS-120000", "2027-01-09 09:00"),
            "Alpha120000",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(1,)])
        self.post_ok(
            "/confined-entries",
            self.entry("CE-120002", "CS-120002", "2027-01-09 09:00"),
        )
        self.assertEqual(self.live(), [(2,)])
        self.refused(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished120000"},
            "CE-120002",
            "2027-01-10",
        )
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])


if __name__ == "__main__":
    unittest.main()
