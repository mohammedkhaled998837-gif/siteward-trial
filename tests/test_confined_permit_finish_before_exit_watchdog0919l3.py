"""A confined-space permit cannot finish before the recorded exit.

Hand calculation first (today 2027-01-11): permit CS-0919L3 runs
08:00-16:00; entry CE-0919L3 at 09:00, exit recorded 10:30 (90
minutes inside, 0 inside after). Closing or cancelling at 10:00 is
30 minutes before that exit, so both are refused naming the permit,
the entry, the entrants and both moments; the permit stays open
with no finish event. Closing at 10:30, the exit minute itself,
stands as cancelled_retained.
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


class ConfinedPermitFinishBeforeExitWatchdog0919L3Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha0919L3 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0919L3",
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
            "Ann0919L3,Ann0919L3,Fitter,Alpha0919L3,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob0919L3,Bob0919L3,Fitter,Alpha0919L3,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster0919l3.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN0919L3", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-0919L3",
                "type": "confined_space",
                "site": "Alpha0919L3",
                "location": "Tank 0919L3",
                "company_id": "OWN0919L3",
                "issued_by": "Dan0919L3",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann0919L3;Bob0919L3",
                "controls": "attendant Cara0919L3; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-0919L3",
                "permit_id": "CS-0919L3",
                "space": "Tank 0919L3",
                "entrants": "Ann0919L3;Bob0919L3",
                "attendant": "Cara0919L3",
                "entry_supervisor": "Dan0919L3",
                "entered_at": "2027-01-11 09:00",
                "rescue": "Rescue team0919L3, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve0919L3,2027-01-11 08:55",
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

    def test_permit_cannot_finish_before_recorded_exit(self) -> None:
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara0919L3"},
        )
        self.assertEqual(
            self.sql("SELECT entry_id, exited_at, withdrawn FROM confined_entries"),
            [("CE-0919L3", "2027-01-11 10:30", 0)],
        )
        for verb, at_field in (("close", "closed_at"), ("cancel", "cancelled_at")):
            status, _h, body = self.c.post(
                f"/permits/1/{verb}",
                {"reason": "work done0919L3", at_field: "2027-01-11T10:00"},
            )
            self.assertFalse(status.startswith("303"), (verb, status, body[-400:]))
            self.assertIn("CS-0919L3", body)
            self.assertIn("CE-0919L3", body)
            self.assertIn("Ann0919L3", body)
            self.assertIn("Bob0919L3", body)
            self.assertIn("2027-01-11 10:30", body)
            self.assertIn("2027-01-11T10:00", body)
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

        # Control: finishing in the exit minute itself stands.
        status, _h, body = self.c.post(
            "/permits/1/close",
            {"reason": "work done0919L3", "closed_at": "2027-01-11T10:30"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql("SELECT state, closed_at FROM permits"),
            [("cancelled_retained", "2027-01-11T10:30")],
        )


if __name__ == "__main__":
    unittest.main()
