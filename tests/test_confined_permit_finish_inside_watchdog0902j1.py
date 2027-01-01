"""A confined-space permit cannot finish over people still inside.

Hand expectation first (today 2027-01-11): permit CS-0902J1 runs
08:00-16:00; entry CE-0902J1 at 09:00 puts Ann0902J1 and Bob0902J1
inside (2 inside, 1 open entry). Closing or cancelling the permit
at 12:00 while that entry has no exit would finish the permit over
people still in the space, so both are refused naming the permit,
the entry and the entrants; the permit stays open with no close
event. After the exit is recorded at 10:30 (0 inside), closing at
12:00 stands.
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


class ConfinedPermitFinishInsideWatchdog0902J1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha0902J1 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0902J1",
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
            "Ann0902J1,Ann0902J1,Fitter,Alpha0902J1,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob0902J1,Bob0902J1,Fitter,Alpha0902J1,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster0902j1.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN0902J1", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-0902J1",
                "type": "confined_space",
                "site": "Alpha0902J1",
                "location": "Tank 0902J1",
                "company_id": "OWN0902J1",
                "issued_by": "Dan0902J1",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann0902J1;Bob0902J1",
                "controls": "attendant Cara0902J1; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-0902J1",
                "permit_id": "CS-0902J1",
                "space": "Tank 0902J1",
                "entrants": "Ann0902J1;Bob0902J1",
                "attendant": "Cara0902J1",
                "entry_supervisor": "Dan0902J1",
                "entered_at": "2027-01-11 09:00",
                "rescue": "Rescue team0902J1, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve0902J1,2027-01-11 08:55",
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

    def test_permit_cannot_finish_while_entrants_inside(self) -> None:
        self.assertEqual(
            self.sql("SELECT entry_id, exited_at, withdrawn FROM confined_entries"),
            [("CE-0902J1", "", 0)],
        )
        for verb, at_field in (("close", "closed_at"), ("cancel", "cancelled_at")):
            status, _h, body = self.c.post(
                f"/permits/1/{verb}",
                {"reason": "work done0902J1", at_field: "2027-01-11T12:00"},
            )
            self.assertFalse(status.startswith("303"), (verb, status, body[-400:]))
            self.assertIn("CS-0902J1", body)
            self.assertIn("CE-0902J1", body)
            self.assertIn("Ann0902J1", body)
            self.assertIn("Bob0902J1", body)
            self.assertIn("still inside", body)
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits"),
            [("open", "")],
        )
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM permit_events "
                "WHERE event IN ('closed', 'cancelled', 'cancelled_retained')"
            ),
            [(0,)],
        )

        # Control: once the exit is recorded, closing stands.
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara0902J1"},
        )
        status, _h, body = self.c.post(
            "/permits/1/close",
            {"reason": "work done0902J1", "closed_at": "2027-01-11T12:00"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits"),
            [("cancelled_retained", "2027-01-11T12:00")],
        )


if __name__ == "__main__":
    unittest.main()
