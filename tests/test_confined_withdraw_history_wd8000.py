"""Confined entry withdraw and restore stay in entry history.

Hand calculation first (today 2027-01-11):
- Permit CS-8000 confined_space 08:00-16:00. Entry CE-8000:
  entrants Ann8000;Bob8000 = 2 inside, attendant Cara8000,
  supervisor Dan8000, entered 09:00, oxygen 20.9 at_least 19.5
  within its entered limit.
- Exit 10:30: inside 0, closed 1.
- Withdraw "entered twice8000": closed 0, detail names it.
- Restore "entry confirmed8000": closed 1, inside 0, and the
  detail page and CSV correction_note name BOTH reasons; the
  restored entry does not read as never withdrawn.
- Withdraw again "wrong tank8000": closed 0 and all three
  events stay named.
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


class ConfinedWithdrawHistoryWd8000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined8000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm8000",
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
            "Ann8000,Ann8000,Fitter,Tank Farm8000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob8000,Bob8000,Fitter,Tank Farm8000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster8000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-8000",
                "type": "confined_space",
                "site": "Tank Farm8000",
                "location": "Tank 48000",
                "company_id": "OWN",
                "issued_by": "Dan8000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann8000;Bob8000",
                "controls": "attendant Cara8000; rescue team on call",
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

    def test_withdraw_restore_history_kept(self) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-8000",
                "permit_id": "CS-8000",
                "space": "Tank 48000",
                "entrants": "Ann8000;Bob8000",
                "attendant": "Cara8000",
                "entry_supervisor": "Dan8000",
                "entered_at": "2027-01-11 09:00",
                "rescue": "Rescue team8000, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve8000,2027-01-11 08:55",
                "notes": "",
            },
        )
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        pk = self.sql("SELECT id FROM confined_entries")[0][0]

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara8000"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "entered twice8000"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 0", page)
        self.assertIn("entered twice8000", self.get_ok(f"/confined-entries/{pk}"))

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "restore", "reason": "entry confirmed8000"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)
        detail = self.get_ok(f"/confined-entries/{pk}")
        self.assertIn("entered twice8000", detail)
        self.assertIn("entry confirmed8000", detail)
        csv_text = self.get_ok("/confined-entries.csv")
        self.assertIn("entered twice8000", csv_text)
        self.assertIn("entry confirmed8000", csv_text)

        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "wrong tank8000"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("closed entries: 0", page)
        detail = self.get_ok(f"/confined-entries/{pk}")
        self.assertIn("entered twice8000", detail)
        self.assertIn("entry confirmed8000", detail)
        self.assertIn("wrong tank8000", detail)


if __name__ == "__main__":
    unittest.main()
