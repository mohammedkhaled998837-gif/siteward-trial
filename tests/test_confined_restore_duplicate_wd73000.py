"""Restoring a confined entry identical to a live one refused.

Hand calculation first (today 2027-01-11): permit CS-73000
confined_space 08:00-16:00 at Tank Farm73000. Entry CE-73000:
space Tank 473000, entrants Ann73000;Bob73000 (inside 2),
attendant Cara73000, supervisor Dan73000, entered 09:00, rescue
"Rescue team73000, radio channel 3", oxygen 20.9 at_least 19.5
tested Eve73000 08:55. Exit 10:30: inside 0, closed 1.
Withdraw CE-73000 "entered twice73000": closed 0, withdrawn 1.
Re-record the identical entry as CE-73000C (withdrawn does not
block) and exit 10:30: closed 1, withdrawn 1. Restoring the
original CE-73000 must then be refused naming CE-73000C, closed
stays 1, withdrawn stays 1. Withdraw CE-73000C, then restoring
CE-73000 stands: closed 1, withdrawn 1.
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


class ConfinedDuplicateWd73000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined73000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm73000",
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
            "Ann73000,Ann73000,Fitter,Tank Farm73000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob73000,Bob73000,Fitter,Tank Farm73000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster73000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-73000",
                "type": "confined_space",
                "site": "Tank Farm73000",
                "location": "Tank 473000",
                "company_id": "OWN",
                "issued_by": "Dan73000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann73000;Bob73000",
                "controls": "attendant Cara73000; rescue team on call",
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
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-73000",
            "permit_id": "CS-73000",
            "space": "Tank 473000",
            "entrants": "Ann73000;Bob73000",
            "attendant": "Cara73000",
            "entry_supervisor": "Dan73000",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team73000, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve73000,2027-01-11 08:55",
            "notes": "",
        }
        fields.update(over)
        return fields

    def counts(self) -> tuple[int, int]:
        live = int(
            self.sql(
                "SELECT COUNT(*) FROM confined_entries "
                "WHERE NOT withdrawn AND exited_at<>''"
            )[0][0]
        )
        gone = int(
            self.sql("SELECT COUNT(*) FROM confined_entries WHERE withdrawn")[0][0]
        )
        return live, gone

    def test_restore_identical_live_entry_refused(self) -> None:
        self.post_ok("/confined-entries", self.entry())
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara73000"},
        )
        self.assertEqual(self.counts(), (1, 0))
        self.assertIn("closed entries: 1", self.get_ok("/confined-entries"))

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "entered twice73000"},
        )
        self.assertEqual(self.counts(), (0, 1))
        self.post_ok("/confined-entries", self.entry(entry_id="CE-73000C"))
        pk_c = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-73000C'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk_c}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara73000"},
        )
        self.assertEqual(self.counts(), (1, 1))

        status, _h, body = self.c.post(
            f"/confined-entries/{pk}",
            {"form": "restore", "reason": "sheet confirmed73000"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("CE-73000C", body, (status, body[-600:]))
        self.assertEqual(self.counts(), (1, 1))
        self.assertIn("closed entries: 1", self.get_ok("/confined-entries"))

        self.post_ok(
            f"/confined-entries/{pk_c}",
            {"form": "withdraw", "reason": "wrong copy73000"},
        )
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "restore", "reason": "sheet confirmed73000"},
        )
        self.assertEqual(self.counts(), (1, 1))
        self.assertIn("closed entries: 1", self.get_ok("/confined-entries"))


if __name__ == "__main__":
    unittest.main()
