"""A confined entry cannot reopen onto a finished permit.

Hand calculation first (today 2027-01-11): permit CS-0923L6
08:00-16:00; entry CE-0923L6 at 09:00 puts Ann0923L6 and
Bob0923L6 inside (2), exit 10:30 leaves 0. Control reopen while
the permit is open stands (2 inside), exit again 11:00 (0).
Entry CE2-0923L6 at 11:05 (2 inside) is withdrawn while open, so
live inside is 0 and closing the permit at 12:00 stands
(cancelled_retained). Reopening CE-0923L6 then would put 2 people
inside under a finished permit: refused naming permit, entry and
state, exit stays 11:00, inside stays 0. Restoring the still-open
CE2-0923L6 is likewise refused; it stays withdrawn.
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


class ConfinedReopenFinishedPermitWatchdog0923L6Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha0923L6 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0923L6",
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
            "Ann0923L6,Ann0923L6,Fitter,Alpha0923L6,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob0923L6,Bob0923L6,Fitter,Alpha0923L6,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster0923l6.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN0923L6", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-0923L6",
                "type": "confined_space",
                "site": "Alpha0923L6",
                "location": "Tank 0923L6",
                "company_id": "OWN0923L6",
                "issued_by": "Dan0923L6",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann0923L6;Bob0923L6",
                "controls": "attendant Cara0923L6; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-0923L6",
                "permit_id": "CS-0923L6",
                "space": "Tank 0923L6",
                "entrants": "Ann0923L6;Bob0923L6",
                "attendant": "Cara0923L6",
                "entry_supervisor": "Dan0923L6",
                "entered_at": "2027-01-11 09:00",
                "rescue": "Rescue team0923L6, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve0923L6,2027-01-11 08:55",
                "notes": "",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def test_reopen_and_restore_open_refused_on_finished_permit(self) -> None:
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara0923L6"},
        )
        # Control: reopen while the permit is open stands.
        self.post_ok(
            "/confined-entries/1",
            {"form": "reopen", "reason": "exit logged early0923l6"},
        )
        self.assertEqual(
            self.sql("SELECT exited_at FROM confined_entries WHERE id=1"), [("",)]
        )
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-11 11:00", "actor": "Cara0923L6"},
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE2-0923L6",
                "permit_id": "CS-0923L6",
                "space": "Tank 0923L6",
                "entrants": "Ann0923L6;Bob0923L6",
                "attendant": "Cara0923L6",
                "entry_supervisor": "Dan0923L6",
                "entered_at": "2027-01-11 11:05",
                "rescue": "Rescue team0923L6, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve0923L6,2027-01-11 11:00",
                "notes": "",
            },
        )
        self.post_ok(
            "/confined-entries/2",
            {"form": "withdraw", "reason": "logged in error0923l6"},
        )
        status, _h, body = self.c.post(
            "/permits/1/close",
            {"reason": "work done0923l6", "closed_at": "2027-01-11T12:00"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits"),
            [("cancelled_retained", "2027-01-11T12:00")],
        )

        status, _h, body = self.c.post(
            "/confined-entries/1",
            {"form": "reopen", "reason": "fix the exit time0923l6"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("CS-0923L6", body)
        self.assertIn("CE-0923L6", body)
        self.assertIn("cancelled_retained", body)
        self.assertEqual(
            self.sql("SELECT exited_at, withdrawn FROM confined_entries WHERE id=1"),
            [("2027-01-11 11:00", 0)],
        )

        status, _h, body = self.c.post(
            "/confined-entries/2",
            {"form": "restore", "reason": "it did happen0923l6"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("CS-0923L6", body)
        self.assertIn("CE2-0923L6", body)
        self.assertEqual(
            self.sql("SELECT exited_at, withdrawn FROM confined_entries WHERE id=2"),
            [("", 1)],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM confined_entries "
                "WHERE NOT withdrawn AND exited_at=''"
            ),
            [(0,)],
        )


if __name__ == "__main__":
    unittest.main()
