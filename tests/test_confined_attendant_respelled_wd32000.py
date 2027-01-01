"""Respelled confined attendant/entrant names refused by identity.

Hand calculation first (today 2027-01-11): permit CS-32000 08:00-16:00;
entry CE-32000 entered 09:00, entrants "Ann 32000;Bob32000" (inside 2),
attendant Sara32000 outside, supervisor Dana32000: open 1, inside 2.
Creating an entry with entrant "Omar 32000" and attendant
"omar   32000" (the same person respelled) must be refused: the
attendant stays outside (1926.1204(f))
however the name is spelled; entries stay 1. Listing entrants
"Omar 32000;omar   32000" (same person twice) must be refused so the
headcount stays exact. Changing CE-32000's attendant to "ANN  32000"
must be refused, attendant stays Sara32000, no history line. A second
open entry naming "ann  32000" while Ann 32000 is already inside must
be refused naming her. A different entrant Omar32000 stands:
open 2, inside 3.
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


class ConfinedAttendantRespelledWd32000Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined32000 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm32000",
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
            "Ann32000,Ann 32000,Fitter,Tank Farm32000,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob32000,Bob32000,Fitter,Tank Farm32000,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster32000.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-32000",
                "type": "confined_space",
                "site": "Tank Farm32000",
                "location": "Tank 432000",
                "company_id": "OWN",
                "issued_by": "Dana32000",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Ann32000;Bob32000",
                "controls": "attendant Sara32000; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok("/confined-entries", self.entry())

    def tearDown(self) -> None:
        os.unlink(self.db)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-32000",
            "permit_id": "CS-32000",
            "space": "Tank 432000",
            "entrants": "Ann 32000;Bob32000",
            "attendant": "Sara32000",
            "entry_supervisor": "Dana32000",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team32000, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve32000,2027-01-11 08:55",
            "notes": "",
        }
        fields.update(over)
        return fields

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

    def entries(self) -> list[tuple[Any, ...]]:
        return self.sql(
            "SELECT entry_id, entrants, attendant FROM confined_entries ORDER BY id"
        )

    def test_respelled_attendant_and_entrant_refused_counts_stand(self) -> None:
        self.assertIn("inside now: 2", self.get_ok("/confined-entries"))
        standing = [("CE-32000", "Ann 32000;Bob32000", "Sara32000")]

        # Attendant respelled from an entrant on create.
        _s, _h, body = self.c.post(
            "/confined-entries",
            self.entry(
                entry_id="CE-32000B",
                space="Tank 532000",
                entrants="Omar 32000",
                attendant="omar   32000",
                entered_at="2027-01-11 09:30",
            ),
        )
        self.assertIn("also listed as an entrant", body)
        self.assertEqual(self.entries(), standing)

        # Same entrant twice, respelled.
        _s, _h, body = self.c.post(
            "/confined-entries",
            self.entry(
                entry_id="CE-32000C",
                space="Tank 532000",
                entrants="Omar 32000;omar   32000",
                entered_at="2027-01-11 09:45",
            ),
        )
        self.assertIn("same person twice", body)
        self.assertEqual(self.entries(), standing)

        # Attendant change to a respelled entrant.
        _s, _h, body = self.c.post(
            "/confined-entries/1",
            {
                "form": "attendant",
                "attendant": "ANN  32000",
                "reason": "Sara32000 shift ended",
            },
        )
        self.assertIn("also listed as an entrant", body)
        self.assertEqual(self.entries(), standing)
        self.assertEqual(
            self.sql(
                "SELECT detail FROM audit_log WHERE entity='confined_entry' "
                "AND event='attendant_changed'"
            ),
            [],
        )

        # Respelled entrant already inside on the open entry.
        _s, _h, body = self.c.post(
            "/confined-entries",
            self.entry(
                entry_id="CE-32000D",
                space="Tank 532000",
                entrants="ann  32000",
                entered_at="2027-01-11 10:00",
            ),
        )
        self.assertIn("already inside", body)
        self.assertEqual(self.entries(), standing)

        # A genuinely different entrant stands: open 2, inside 3.
        status, _h, _b = self.c.post(
            "/confined-entries",
            self.entry(
                entry_id="CE-32000E",
                space="Tank 532000",
                entrants="Omar32000",
                entered_at="2027-01-11 10:30",
            ),
        )
        self.assertTrue(status.startswith("303"), status)
        self.assertEqual(len(self.entries()), 2)
        self.assertIn("inside now: 3", self.get_ok("/confined-entries"))


if __name__ == "__main__":
    unittest.main()
