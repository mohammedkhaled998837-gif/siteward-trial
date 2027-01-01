"""A confined reading tested before its site opened is refused.

Hand calculation first (today 2027-01-11): Alpha1050S33 opened
2027-01-05; confined_space permit CS1050S33 there 2027-01-06
08:00 to 16:00. Entry E1050S33 entered 2027-01-06 09:00 with an
oxygen reading tested 2027-01-04 09:00, before the site opened,
is refused naming Alpha1050S33 and 2027-01-05 (live 0). The same
entry with the reading tested 2027-01-05 09:00, the opening day,
stands (live 1) and exits 2027-01-06 10:30 (closed 1).
Correcting the opening to 2027-01-06 would strand the reading,
so it is refused naming the confined reading 2027-01-05 and the
opening stays 2027-01-05. Withdraw the entry (live 0), correct
the opening to 2027-01-06 stands, restoring the entry is refused
naming Alpha1050S33 and 2027-01-06 (live stays 0).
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


class ConfinedReadingBeforeOpeningWatchdog1050S33Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha1050S33 Co", "import_date_format": "DMY"},
        )
        self.post_ok("/sites", self.site_fields("2027-01-05"))
        roster = (
            "employee_id,full_name,job_title,site,hire_date,"
            "date_of_birth,sex,employment_type,day_to_day_supervised\n"
            + "".join(
                f"{name}1050S33,{name}1050S33,Fitter,Alpha1050S33,"
                "2026-01-05,2000-01-01,F,employee,yes\n"
                for name in ("Ann", "Cara", "Dan", "Eve")
            )
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1050s33.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(4,)])
        self.post_ok("/companies", {"name": "OWN1050S33", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS1050S33",
                "type": "confined_space",
                "site": "Alpha1050S33",
                "location": "Tank CS1050S33",
                "company_id": "OWN1050S33",
                "issued_by": "Dan1050S33",
                "starts_at": "2027-01-06T08:00",
                "ends_at": "2027-01-06T16:00",
                "workers": "Ann1050S33",
                "controls": "attendant outside; rescue team on call",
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    @staticmethod
    def site_fields(opened: str) -> dict[str, str]:
        return {
            "name": "Alpha1050S33",
            "street_address": "9 Dock Rd",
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
        }

    def entry(self, tested: str) -> dict[str, str]:
        return {
            "entry_id": "E1050S33",
            "permit_id": "CS1050S33",
            "space": "Tank CS1050S33",
            "entrants": "Ann1050S33",
            "attendant": "Cara1050S33",
            "entry_supervisor": "Dan1050S33",
            "entered_at": "2027-01-06 09:00",
            "rescue": "Rescue team1050S33, radio channel 3",
            "readings": f"oxygen,20.9,at_least,19.5,%,Eve1050S33,{tested}",
            "notes": "",
        }

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql("SELECT COUNT(*) FROM confined_entries WHERE withdrawn=0")

    def test_reading_before_opening_refused(self) -> None:
        self.refused(
            "/confined-entries",
            self.entry("2027-01-04 09:00"),
            "Alpha1050S33",
            "2027-01-05",
        )
        self.assertEqual(self.live(), [(0,)])
        self.post_ok("/confined-entries", self.entry("2027-01-05 09:00"))
        self.assertEqual(self.live(), [(1,)])
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-06 10:30", "actor": "Cara1050S33"},
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM confined_entries WHERE exited_at<>''"),
            [(1,)],
        )
        self.refused(
            "/sites/1",
            self.site_fields("2027-01-06"),
            "confined reading",
            "2027-01-05",
        )
        self.assertEqual(
            self.sql("SELECT opened_date FROM sites WHERE id=1"), [("2027-01-05",)]
        )
        self.post_ok(
            "/confined-entries/1", {"form": "withdraw", "reason": "entered twice"}
        )
        self.assertEqual(self.live(), [(0,)])
        self.post_ok("/sites/1", self.site_fields("2027-01-06"))
        self.assertEqual(
            self.sql("SELECT opened_date FROM sites WHERE id=1"), [("2027-01-06",)]
        )
        self.refused(
            "/confined-entries/1",
            {"form": "restore", "reason": "needed"},
            "Alpha1050S33",
            "2027-01-06",
        )
        self.assertEqual(self.live(), [(0,)])


if __name__ == "__main__":
    unittest.main()
