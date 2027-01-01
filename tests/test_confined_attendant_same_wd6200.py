"""Confined attendant change to the recorded attendant refused.

Hand calculation first (today 2027-01-11): permit CS-6200 runs
08:00-16:00; entry CE-6200 entered 09:00 with Ann6200 and Bob6200
inside (2 entrants), attendant Sara6200 outside, supervisor
Dana6200, no exit: entry open, inside now 2, attendant-change
history lines 0. Changing the attendant to Sara6200 again must be
refused by name with nothing stored and no history line. A real
change to Omar6200 writes exactly one Sara6200 -> Omar6200 line;
resubmitting Omar6200 is refused and history stays one line.
Blank attendant and blank reason stay refused.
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


class ConfinedAttendantSameWd6200Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined6200 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm6200",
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
            "Ann6200,Ann6200,Fitter,Tank Farm6200,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob6200,Bob6200,Fitter,Tank Farm6200,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster6200.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-6200",
                "type": "confined_space",
                "site": "Tank Farm6200",
                "location": "Tank 46200",
                "company_id": "OWN",
                "issued_by": "Dana6200",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann6200;Bob6200",
                "controls": "attendant Sara6200; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-6200",
                "permit_id": "CS-6200",
                "space": "Tank 46200",
                "entrants": "Ann6200;Bob6200",
                "attendant": "Sara6200",
                "entry_supervisor": "Dana6200",
                "entered_at": "2027-01-11 09:00",
                "rescue": "Rescue team6200, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve6200,2027-01-11 08:55",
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

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def change(self, **over: str) -> tuple[str, str]:
        fields = {
            "form": "attendant",
            "attendant": "Omar6200",
            "reason": "Sara6200 shift ended",
        }
        fields.update(over)
        status, _h, body = self.c.post("/confined-entries/1", fields)
        return status, str(body)

    def history(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT detail FROM audit_log WHERE entity='confined_entry' "
            "AND entity_id='CE-6200' AND event='attendant_changed' ORDER BY id"
        )

    def test_change_to_recorded_attendant_refused_history_stands(self) -> None:
        entries = self.get_ok("/confined-entries")
        self.assertIn("inside now: 2", entries)
        for over, needle in (
            ({"attendant": ""}, "attendant is empty"),
            ({"reason": ""}, "reason is empty"),
            (
                {"attendant": "Sara6200", "reason": "second window resubmitted"},
                "already the attendant",
            ),
        ):
            _status, body = self.change(**over)
            self.assertIn(needle, body)
            self.assertEqual(
                self.sql(
                    "SELECT attendant, exited_at, withdrawn FROM confined_entries"
                ),
                [("Sara6200", "", 0)],
            )
            self.assertEqual(self.history(), [])

        status, _body = self.change()
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(
            self.sql("SELECT attendant, exited_at, withdrawn FROM confined_entries"),
            [("Omar6200", "", 0)],
        )
        self.assertEqual(
            self.history(), [("Sara6200 -> Omar6200: Sara6200 shift ended",)]
        )
        page = self.get_ok("/confined-entries/1")
        self.assertIn("attendant Omar6200", page)
        self.assertIn("Ann6200;Bob6200", page)
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))

        _status, body = self.change(reason="second window resubmitted")
        self.assertIn("already the attendant", body)
        self.assertEqual(
            self.sql("SELECT attendant FROM confined_entries"), [("Omar6200",)]
        )
        self.assertEqual(
            self.history(), [("Sara6200 -> Omar6200: Sara6200 shift ended",)]
        )


if __name__ == "__main__":
    unittest.main()
