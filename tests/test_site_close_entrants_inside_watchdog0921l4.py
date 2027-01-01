"""A site cannot close over entrants still inside a confined space.

Hand expectation first (today 2027-01-11): site Alpha0921L4 opened
2026-12-01; confined permit CS-0921L4 runs 2027-01-06 08:00-16:00;
entry CE-0921L4 at 09:00 puts Ann0921L4 and Bob0921L4 inside
(2 inside, 1 live entry with no exit). Closing the site on
2027-01-08 while that entry has no exit would close the site over
people still in the space, so it is refused naming the entry and
the entrants; the site stays open. After the exit is recorded at
10:30 (0 inside), closing on 2027-01-08 stands.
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


class SiteCloseEntrantsInsideWatchdog0921L4Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha0921L4 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha0921L4",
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
            "Ann0921L4,Ann0921L4,Fitter,Alpha0921L4,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob0921L4,Bob0921L4,Fitter,Alpha0921L4,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster0921l4.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN0921L4", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-0921L4",
                "type": "confined_space",
                "site": "Alpha0921L4",
                "location": "Tank 0921L4",
                "company_id": "OWN0921L4",
                "issued_by": "Dan0921L4",
                "starts_at": "2027-01-06T08:00",
                "ends_at": "2027-01-06T16:00",
                "workers": "Ann0921L4;Bob0921L4",
                "controls": "attendant Cara0921L4; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": "CE-0921L4",
                "permit_id": "CS-0921L4",
                "space": "Tank 0921L4",
                "entrants": "Ann0921L4;Bob0921L4",
                "attendant": "Cara0921L4",
                "entry_supervisor": "Dan0921L4",
                "entered_at": "2027-01-06 09:00",
                "rescue": "Rescue team0921L4, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve0921L4,2027-01-06 08:55",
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

    def test_site_cannot_close_while_entrants_inside(self) -> None:
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM confined_entries "
                "WHERE withdrawn=0 AND exited_at=''"
            ),
            [(1,)],
        )
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "done0921l4"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("CE-0921L4", body)
        self.assertIn("Ann0921L4", body)
        self.assertIn("Bob0921L4", body)
        self.assertIn("still inside", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("",)])

        # Control: once the exit is recorded, closing stands.
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-06 10:30", "actor": "Cara0921L4"},
        )
        status, _h, body = self.c.post(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "done0921l4"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.sql("SELECT closed_date FROM sites"), [("2027-01-08",)])


if __name__ == "__main__":
    unittest.main()
