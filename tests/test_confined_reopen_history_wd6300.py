"""Confined entry reopened twice keeps both reopen reasons.

Hand calculation first (today 2027-01-11):
- Permit CS-6300 confined_space 08:00-16:00. Entry CE-6300:
  entrants Ann6300;Bob6300 = 2 inside, attendant Cara6300,
  supervisor Dan6300, entered 09:00, oxygen 20.9 at_least 19.5
  within its entered limit.
- Exit 10:30: inside 0, closed 1.
- Reopen "exit logged early6300": inside 2 again, history names it.
- Exit 11:00, reopen "crew sent back in6300": inside 2, history
  names BOTH reasons; the first reopen is not erased.
- Exit 11:30, blank-reason reopen refused, entry stays closed.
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


class ConfinedReopenHistoryWd6300Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined6300 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm6300",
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
            "Ann6300,Ann6300,Fitter,Tank Farm6300,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob6300,Bob6300,Fitter,Tank Farm6300,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster6300.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-6300",
                "type": "confined_space",
                "site": "Tank Farm6300",
                "location": "Tank 46300",
                "company_id": "OWN",
                "issued_by": "Dan6300",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann6300;Bob6300",
                "controls": "attendant Cara6300; rescue team on call",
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

    def test_reopen_twice_keeps_both_reasons(self) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-6300",
                "permit_id": "CS-6300",
                "space": "Tank 46300",
                "entrants": "Ann6300;Bob6300",
                "attendant": "Cara6300",
                "entry_supervisor": "Dan6300",
                "entered_at": "2027-01-11 09:00",
                "rescue": "Rescue team6300, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve6300,2027-01-11 08:55",
                "notes": "",
            },
        )
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        pk = self.sql("SELECT id FROM confined_entries")[0][0]

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara6300"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "reopen", "reason": "exit logged early6300"},
        )
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        self.assertIn("exit logged early6300", self.get_ok(f"/confined-entries/{pk}"))

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 11:00", "actor": "Cara6300"},
        )
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "reopen", "reason": "crew sent back in6300"},
        )
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        detail = self.get_ok(f"/confined-entries/{pk}")
        self.assertIn("crew sent back in6300", detail)
        self.assertIn("exit logged early6300", detail)

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 11:30", "actor": "Cara6300"},
        )
        status, _h, body = self.c.post(
            f"/confined-entries/{pk}", {"form": "reopen", "reason": ""}
        )
        self.assertIn("reason is empty", body, (status, body[-400:]))
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)


if __name__ == "__main__":
    unittest.main()
