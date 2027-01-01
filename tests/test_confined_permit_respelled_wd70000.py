"""Confined entry finds its permit respelled (wd70000).

Hand calculation first (today 2027-01-11): permit "CS 70000"
confined_space 08:00-16:00 at Tank Farm70000. Entry CE-70000
referencing it as "cs  70000" (lowercase, double space),
entrants Ann70000;Bob70000 entered 09:00: entry stands,
inside now 2, entries 1, standing spelling "CS 70000" shown.
Entry CE-70000B referencing "CS 70099" refused naming it not
recorded, entries stay 1. Exit 10:30: inside now 0, closed 1.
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


class ConfinedPermitRespelledWd70000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined70000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm70000",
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
            "Ann70000,Ann70000,Fitter,Tank Farm70000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob70000,Bob70000,Fitter,Tank Farm70000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster70000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS 70000",
                "type": "confined_space",
                "site": "Tank Farm70000",
                "location": "Tank 70000",
                "company_id": "OWN",
                "issued_by": "Dan70000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann70000;Bob70000",
                "controls": "attendant Cara70000; rescue team on call",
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
            "entry_id": "CE-70000",
            "permit_id": "cs  70000",
            "space": "Tank 70000",
            "entrants": "Ann70000;Bob70000",
            "attendant": "Cara70000",
            "entry_supervisor": "Dan70000",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team70000, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve70000,2027-01-11 08:55",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_respelled_permit_reference_stands(self) -> None:
        self.post_ok("/confined-entries", self.entry())
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 2", page)
        self.assertIn("CS 70000", page)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(1,)])

        status, _h, body = self.c.post(
            "/confined-entries",
            self.entry(entry_id="CE-70000B", permit_id="CS 70099"),
        )
        self.assertIn("CS 70099", body, (status, body[-600:]))
        self.assertIn("not recorded", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(1,)])

        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara70000"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)


if __name__ == "__main__":
    unittest.main()
