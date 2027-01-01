"""Identical live confined entry under a new id refused (wd16000).

Hand calculation first (today 2027-01-11): permit CS-16000
confined_space 08:00-16:00 at Tank Farm16000. Entry CE-16000:
space Tank 416000, entrants Ann16000;Bob16000 (inside 2),
attendant Cara16000, supervisor Dan16000, entered 09:00, rescue
"Rescue team16000, radio channel 3", oxygen 20.9 at_least 19.5
tested Eve16000 08:55. Exit 10:30: inside 0, closed 1.
Resubmitting the identical entry as CE-16000B must be refused
naming CE-16000, closed stays 1. After withdrawing CE-16000
"entered twice16000", re-recording the identical entry is
accepted because a withdrawn entry does not block; after its
exit closed 1, withdrawn 1. A different entry (entered 11:00,
readings 10:55) is accepted; after its exit 12:00 closed 2.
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


class ConfinedDuplicateWd16000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined16000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm16000",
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
            "Ann16000,Ann16000,Fitter,Tank Farm16000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob16000,Bob16000,Fitter,Tank Farm16000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster16000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-16000",
                "type": "confined_space",
                "site": "Tank Farm16000",
                "location": "Tank 416000",
                "company_id": "OWN",
                "issued_by": "Dan16000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann16000;Bob16000",
                "controls": "attendant Cara16000; rescue team on call",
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
        self.assertTrue(status.startswith("303"), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-16000",
            "permit_id": "CS-16000",
            "space": "Tank 416000",
            "entrants": "Ann16000;Bob16000",
            "attendant": "Cara16000",
            "entry_supervisor": "Dan16000",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team16000, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve16000,2027-01-11 08:55",
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_identical_live_entry_refused(self) -> None:
        self.post_ok("/confined-entries", self.entry())
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara16000"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)

        status, _h, body = self.c.post(
            "/confined-entries", self.entry(entry_id="CE-16000B")
        )
        self.assertIn("CE-16000", body, (status, body[-600:]))
        self.assertIn("closed entries: 1", self.get_ok("/confined-entries"))
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM confined_entries WHERE NOT withdrawn"),
            [(1,)],
        )

        # Withdraw and re-record the identical entry before the
        # later CE-16000C exists: a backdated entry overlapping
        # a later closed entry for the same entrants is refused
        # (2fd484f7).
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "entered twice16000"},
        )
        self.post_ok("/confined-entries", self.entry(entry_id="CE-16000D"))
        pk_d = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-16000D'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk_d}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara16000"},
        )
        self.assertIn("closed entries: 1", self.get_ok("/confined-entries"))

        self.post_ok(
            "/confined-entries",
            self.entry(
                entry_id="CE-16000C",
                entered_at="2027-01-11 11:00",
                readings="oxygen,20.9,at_least,19.5,%,Eve16000,2027-01-11 10:55",
            ),
        )
        pk_c = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-16000C'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk_c}",
            {"form": "exit", "exited_at": "2027-01-11 12:00", "actor": "Cara16000"},
        )
        self.assertIn("closed entries: 2", self.get_ok("/confined-entries"))

        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM confined_entries WHERE withdrawn"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
