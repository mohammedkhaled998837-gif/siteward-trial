"""A suspended confined-space permit authorizes nobody inside.

Hand numbers (today 2027-01-11, site Alpha12109 opened
2026-12-01): import CS-12109 (confined_space, suspended) and
CS-12109B (confined_space, open), both 2027-01-11T08:00..16:00,
so 2 permits stand. Entry CE-12109 for 1 entrant entered 09:00
with oxygen 20.9 at_least 19.5 % tested 08:55 against the
suspended permit is refused naming the permit and its suspended
state: confined_entries 0, inside now 0. The same entry against
the open permit stands: confined_entries 1, inside now 1.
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

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,"
    "starts_at,ends_at,state,workers,controls,closed_at,"
    "close_note\n"
)


def permit_row(pid: str, state: str) -> str:
    return (
        f"{pid},confined_space,Alpha12109,Tank {pid},OWN12109,"
        f"Dan12109,2027-01-11T08:00,2027-01-11T16:00,{state},"
        "Ann12109,attendant Cara12109; rescue team on call,,\n"
    )


class SuspendedPermitEntryTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Suspended12109 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha12109",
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
            "Ann12109,Ann12109,Fitter,Alpha12109,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster12109.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN12109", "kind": "subcontractor"})
        csv_text = (
            HEADER
            + permit_row("CS-12109", "suspended")
            + permit_row("CS-12109B", "open")
        )
        status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits12109.csv", csv_text.encode())},
        )
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT permit_id, state FROM permits ORDER BY permit_id"),
            [("CS-12109", "suspended"), ("CS-12109B", "open")],
            body[-600:],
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

    def entry(self, permit_id: str) -> dict[str, str]:
        return {
            "entry_id": "CE-12109",
            "permit_id": permit_id,
            "space": "Tank 12109",
            "entrants": "Ann12109",
            "attendant": "Cara12109",
            "entry_supervisor": "Dan12109",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team12109, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve12109,2027-01-11 08:55",
            "notes": "",
        }

    def test_suspended_permit_refuses_entry_open_stands(self) -> None:
        status, _h, body = self.c.post("/confined-entries", self.entry("CS-12109"))
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("CS-12109", body)
        self.assertIn("suspended", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(0,)])
        _s, _h, page = self.c.request("GET", "/confined-entries")
        self.assertIn("inside now: 0", page)

        self.post_ok("/confined-entries", self.entry("CS-12109B"))
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(1,)])
        _s, _h, page = self.c.request("GET", "/confined-entries")
        self.assertIn("inside now: 1", page)


if __name__ == "__main__":
    unittest.main()
