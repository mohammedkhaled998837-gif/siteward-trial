"""Closed confined entry attendant corrected to a person inside.

Hand calculation first (today 2027-01-11, site Alpha1210S35):
CE-A1210S35 entrants Ann1210S35;Bob1210S35, attendant
Caraa1210S35, in 08:00 out 10:00 closed. CE-B1210S35 entrants
Mona1210S35;Omar1210S35 in 09:00 out 11:00: overlap 09:00-10:00
is 60 minutes, so correcting CE-A's attendant to Mona1210S35 is
refused naming CE-B1210S35 and Caraa1210S35 stays. CE-C1210S35
entrants Liam1210S35;Noah1210S35 in 10:00 out 11:00 touches
CE-A at 10:00 exactly (0 minutes), so correcting to Liam1210S35
stands, closed status and times unchanged.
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


class ConfinedAttendantCorrectOverlapTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha1210S35 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S35",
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
            + "".join(
                f"{name},{name},Fitter,Alpha1210S35,2026-01-05,"
                "2000-01-01,F,employee,yes\n"
                for name in (
                    "Ann1210S35",
                    "Bob1210S35",
                    "Mona1210S35",
                    "Omar1210S35",
                    "Liam1210S35",
                    "Noah1210S35",
                )
            )
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1210s35.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        self.entry(
            "A",
            "Tank A1210S35",
            "Ann1210S35;Bob1210S35",
            "Caraa1210S35",
            "2027-01-11 08:00",
            "2027-01-11 10:00",
        )
        self.entry(
            "B",
            "Tank B1210S35",
            "Mona1210S35;Omar1210S35",
            "Sara1210S35",
            "2027-01-11 09:00",
            "2027-01-11 11:00",
        )
        self.entry(
            "C",
            "Tank C1210S35",
            "Liam1210S35;Noah1210S35",
            "Sara1210S35",
            "2027-01-11 10:00",
            "2027-01-11 11:00",
        )

    def entry(
        self,
        tag: str,
        space: str,
        entrants: str,
        attendant: str,
        entered: str,
        exited: str,
    ) -> None:
        self.post_ok(
            "/permits",
            {
                "permit_id": f"CS-{tag}1210S35",
                "type": "confined_space",
                "site": "Alpha1210S35",
                "location": space,
                "company_id": "OWN",
                "issued_by": "Dana1210S35",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": entrants,
                "controls": f"attendant {attendant}; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": f"CE-{tag}1210S35",
                "permit_id": f"CS-{tag}1210S35",
                "space": space,
                "entrants": entrants,
                "attendant": attendant,
                "entry_supervisor": "Dana1210S35",
                "entered_at": entered,
                "rescue": "Rescue team1210S35, radio channel 3",
                "readings": "oxygen,20.9,at_least,19.5,%,Eve1210S35,2027-01-11 07:55",
                "notes": "",
            },
        )
        pk = self.sql(
            f"SELECT id FROM confined_entries WHERE entry_id='CE-{tag}1210S35'"
        )[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": exited, "actor": "Dana1210S35"},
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

    def correct(self, attendant: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/confined-entries/1",
            {
                "form": "correct_attendant",
                "attendant": attendant,
                "reason": "name misspelled on the entry log",
                "actor": "Dana1210S35",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_correct_to_person_inside_overlapping_entry_refused(self) -> None:
        status, body = self.correct("Mona1210S35")
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("Mona1210S35", body)
        self.assertIn("CE-B1210S35", body)
        self.assertEqual(
            self.sql(
                "SELECT attendant, entered_at, exited_at, withdrawn "
                "FROM confined_entries WHERE entry_id='CE-A1210S35'"
            ),
            [("Caraa1210S35", "2027-01-11 08:00", "2027-01-11 10:00", 0)],
        )
        # Touching at the 10:00 exit moment is no overlap: stands.
        status, body = self.correct("Liam1210S35")
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT attendant, entered_at, exited_at, withdrawn "
                "FROM confined_entries WHERE entry_id='CE-A1210S35'"
            ),
            [("Liam1210S35", "2027-01-11 08:00", "2027-01-11 10:00", 0)],
        )


if __name__ == "__main__":
    unittest.main()
