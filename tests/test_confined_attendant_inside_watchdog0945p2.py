"""An attendant cannot be inside another open confined entry.

Hand expectation first (today 2027-01-11): CE-A0945P2 puts
Ann0945P2 and Bob0945P2 inside (2 inside, 1 open) with Cara0945P2
attending outside. Logging CE-B0945P2 with Ann as attendant, or
with Cara as entrant, is refused naming the person and CE-A, and
nothing is stored. The control entry (Dan inside, Eve attending)
stands: 3 inside, 2 open. Changing CE-B's attendant to Bob,
inside CE-A, is refused; changing to Fay stands. Withdrawing
CE-B, putting Fay inside CE-C, then restoring CE-B is refused
until CE-C exits. Likewise reopening CE-B's exit while Fay is
inside CE-D is refused until CE-D exits.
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

PEOPLE = ("Ann", "Bob", "Cara", "Dan", "Eve", "Fay")


class ConfinedAttendantInsideWatchdog0945P2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha0945P2 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0945P2",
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
                f"{name}0945P2,{name}0945P2,Fitter,Alpha0945P2,"
                "2026-01-05,2000-01-01,F,employee,yes\n"
                for name in PEOPLE
            )
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster0945p2.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(6,)])
        self.post_ok("/companies", {"name": "OWN0945P2", "kind": "subcontractor"})
        for permit_id, workers in (
            ("CS-A0945P2", "Ann0945P2;Bob0945P2"),
            ("CS-B0945P2", "Dan0945P2;Fay0945P2"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "confined_space",
                    "site": "Alpha0945P2",
                    "location": f"Tank {permit_id}",
                    "company_id": "OWN0945P2",
                    "issued_by": "Dan0945P2",
                    "starts_at": "2027-01-11T08:00",
                    "ends_at": "2027-01-11T16:00",
                    "workers": workers,
                    "controls": "attendant outside; rescue team on call",
                    "work_ended_at": "",
                },
            )
        self.entry(
            "CE-A0945P2", "CS-A0945P2", "Ann0945P2;Bob0945P2", "Cara0945P2", "09:00"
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

    def entry_fields(
        self, entry_id: str, permit_id: str, entrants: str, attendant: str, at: str
    ) -> dict[str, str]:
        hour, minute = at.split(":")
        tested = f"2027-01-11 {int(hour):02d}:{int(minute) - 5:02d}"
        if int(minute) < 5:
            tested = f"2027-01-11 {int(hour) - 1:02d}:{int(minute) + 55:02d}"
        return {
            "entry_id": entry_id,
            "permit_id": permit_id,
            "space": f"Tank {permit_id}",
            "entrants": entrants,
            "attendant": attendant,
            "entry_supervisor": "Dan0945P2",
            "entered_at": f"2027-01-11 {at}",
            "rescue": "Rescue team0945P2, radio channel 3",
            "readings": f"oxygen,20.9,at_least,19.5,%,Eve0945P2,{tested}",
            "notes": "",
        }

    def entry(
        self, entry_id: str, permit_id: str, entrants: str, attendant: str, at: str
    ) -> None:
        self.post_ok(
            "/confined-entries",
            self.entry_fields(entry_id, permit_id, entrants, attendant, at),
        )

    def entry_pk(self, entry_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM confined_entries WHERE entry_id='{entry_id}'")[0][
                0
            ]
        )

    def counts(self) -> tuple[int, int, int]:
        live, open_entries, inside = self.sql(
            "SELECT COUNT(*), "
            "SUM(CASE WHEN exited_at='' THEN 1 ELSE 0 END), "
            "COALESCE(SUM(CASE WHEN exited_at='' THEN "
            "LENGTH(entrants) - LENGTH(REPLACE(entrants, ';', '')) + 1 "
            "ELSE 0 END), 0) "
            "FROM confined_entries WHERE withdrawn=0"
        )[0]
        return int(live), int(open_entries or 0), int(inside)

    def act(self, entry_id: str, fields: dict[str, str]) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/confined-entries/{self.entry_pk(entry_id)}", fields
        )
        return status, body

    def test_attendant_inside_another_open_entry_refused(self) -> None:
        self.assertEqual(self.counts(), (1, 1, 2))
        # Attendant already inside CE-A (respelled name).
        status, _h, body = self.c.post(
            "/confined-entries",
            self.entry_fields(
                "CE-B0945P2", "CS-B0945P2", "Dan0945P2", "ann0945p2", "09:30"
            ),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Ann0945P2", body)
        self.assertIn("CE-A0945P2", body)
        self.assertIn("already inside", body)
        self.assertEqual(self.counts(), (1, 1, 2))
        # Entrant is the attendant on CE-A.
        status, _h, body = self.c.post(
            "/confined-entries",
            self.entry_fields(
                "CE-B0945P2", "CS-B0945P2", "Cara0945P2", "Eve0945P2", "09:30"
            ),
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Cara0945P2", body)
        self.assertIn("CE-A0945P2", body)
        self.assertIn("attendant", body)
        self.assertEqual(self.counts(), (1, 1, 2))
        # Control stands.
        self.entry("CE-B0945P2", "CS-B0945P2", "Dan0945P2", "Eve0945P2", "09:30")
        self.assertEqual(self.counts(), (2, 2, 3))
        # Attendant change to a person inside CE-A is refused.
        status, body = self.act(
            "CE-B0945P2",
            {
                "form": "attendant",
                "attendant": "Bob0945P2",
                "reason": "relief0945p2",
            },
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Bob0945P2", body)
        self.assertIn("CE-A0945P2", body)
        self.assertEqual(
            self.sql(
                "SELECT attendant FROM confined_entries WHERE entry_id='CE-B0945P2'"
            ),
            [("Eve0945P2",)],
        )
        status, _body = self.act(
            "CE-B0945P2",
            {
                "form": "attendant",
                "attendant": "Fay0945P2",
                "reason": "relief0945p2",
            },
        )
        self.assertTrue(status.startswith("303"), status)
        # Restore over the attendant now inside CE-C is refused.
        status, _body = self.act(
            "CE-B0945P2", {"form": "withdraw", "reason": "entered twice0945p2"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (1, 1, 2))
        self.entry("CE-C0945P2", "CS-B0945P2", "Fay0945P2", "Eve0945P2", "10:00")
        self.assertEqual(self.counts(), (2, 2, 3))
        status, body = self.act(
            "CE-B0945P2", {"form": "restore", "reason": "not a duplicate0945p2"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Fay0945P2", body)
        self.assertIn("CE-C0945P2", body)
        self.assertEqual(self.counts(), (2, 2, 3))
        status, _body = self.act(
            "CE-C0945P2",
            {"form": "exit", "exited_at": "2027-01-11 11:00", "actor": "Eve0945P2"},
        )
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.act(
            "CE-B0945P2", {"form": "restore", "reason": "not a duplicate0945p2"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (3, 2, 3))
        # Reopen over the attendant now inside CE-D is refused.
        status, _body = self.act(
            "CE-B0945P2",
            {"form": "exit", "exited_at": "2027-01-11 11:30", "actor": "Fay0945P2"},
        )
        self.assertTrue(status.startswith("303"), status)
        self.entry("CE-D0945P2", "CS-B0945P2", "Fay0945P2", "Eve0945P2", "11:45")
        self.assertEqual(self.counts(), (4, 2, 3))
        status, body = self.act(
            "CE-B0945P2", {"form": "reopen", "reason": "exit was wrong0945p2"}
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Fay0945P2", body)
        self.assertIn("CE-D0945P2", body)
        self.assertEqual(self.counts(), (4, 2, 3))
        status, _body = self.act(
            "CE-D0945P2",
            {"form": "exit", "exited_at": "2027-01-11 12:00", "actor": "Eve0945P2"},
        )
        self.assertTrue(status.startswith("303"), status)
        status, _body = self.act(
            "CE-B0945P2", {"form": "reopen", "reason": "exit was wrong0945p2"}
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(self.counts(), (4, 2, 3))
