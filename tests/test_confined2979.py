"""Confined-space entry log on the existing permit.

Hand calculation first (today 2027-01-11):
- Permit CS-2979 confined_space, attendant named in controls.
- Entry CE-2979: entrants Ann2979;Bob2979 = 2 inside, attendant
  Cara2979, supervisor Dan2979.
- Readings: oxygen 20.9 at_least 19.5 % within; H2S 5 at_most
  10 ppm within. Inside: 2, open entries: 1.
- H2S 15 at_most 10 is beyond its entered limit: entry refused
  by name, rows stay 1.
- Attendant listed as entrant: refused, rows stay 1.
- Unknown permit and hot-work permit: refused by name.
- Exit at 10:30: inside 0, closed 1. Export header + 2 rows.
"""

import csv
import io
import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class Confined2979Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined2979 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm2979",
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
            "Ann2979,Ann2979,Fitter,Tank Farm2979,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob2979,Bob2979,Fitter,Tank Farm2979,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster2979.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(2,)])
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        for pid, ptype in (("CS-2979", "confined_space"), ("HW-2979", "hot_work")):
            self.post_ok(
                "/permits",
                {
                    "permit_id": pid,
                    "type": ptype,
                    "site": "Tank Farm2979",
                    "location": "Tank 42979",
                    "company_id": "OWN",
                    "issued_by": "Dan2979",
                    "starts_at": "2027-01-11T08:00",
                    "ends_at": "2027-01-11T16:00",
                    "workers": "Ann2979;Bob2979",
                    "controls": "attendant Cara2979; rescue team on call",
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

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, status, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, **over: str) -> dict[str, str]:
        fields = {
            "entry_id": "CE-2979",
            "permit_id": "CS-2979",
            "space": "Tank 42979",
            "entrants": "Ann2979;Bob2979",
            "attendant": "Cara2979",
            "entry_supervisor": "Dan2979",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team2979, radio channel 3",
            "readings": (
                "oxygen,20.9,at_least,19.5,%,Eve2979,2027-01-11 08:55\n"
                "hydrogen sulfide,5,at_most,10,ppm,Eve2979,2027-01-11 08:56"
            ),
            "notes": "",
        }
        fields.update(over)
        return fields

    def test_entry_gate_exit_and_export(self) -> None:
        self.post_ok("/confined-entries", self.entry())
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 2", page)
        self.assertIn("open entries: 1", page)
        self.assertIn("Cara2979", page)
        self.assertIn("within entered limit", page)

        self.post_refused(
            "/confined-entries",
            self.entry(
                entry_id="CE-BAD2979",
                readings="hydrogen sulfide,15,at_most,10,ppm,Eve2979,2027-01-11 09:05",
            ),
            "beyond its entered limit",
        )
        self.post_refused(
            "/confined-entries",
            self.entry(entry_id="CE-ATT2979", entrants="Ann2979;Cara2979"),
            "attendant",
        )
        self.post_refused(
            "/confined-entries",
            self.entry(entry_id="CE-NOP2979", permit_id="ZZ-2979"),
            "ZZ-2979",
        )
        self.post_refused(
            "/confined-entries",
            self.entry(entry_id="CE-HW2979", permit_id="HW-2979"),
            "not a confined-space permit",
        )
        self.post_refused(
            "/confined-entries",
            self.entry(entry_id="CE-2979"),
            "already recorded",
        )
        self.post_refused(
            "/confined-entries",
            self.entry(
                entry_id="CE-BLANK2979",
                readings="oxygen,,at_least,19.5,%,Eve2979,2027-01-11 08:55",
            ),
            "reading 1",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(1,)])

        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 10:30", "actor": "Cara2979"},
        )
        page = self.get_ok("/confined-entries")
        self.assertIn("inside now: 0", page)
        self.assertIn("closed entries: 1", page)

        status, _h, body = self.c.request("GET", "/confined-entries.csv")
        self.assertTrue(status.startswith("200"), status)
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)  # header + 2 readings
        self.assertIn("CE-2979", rows[1])
        self.assertIn("CS-2979", rows[1])

        # Withdraw/restore with reason from the screen.
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "logged twice2979"},
        )
        self.assertIn("closed entries: 0", self.get_ok("/confined-entries"))
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "restore", "reason": "it was the only log2979"},
        )
        self.assertIn("closed entries: 1", self.get_ok("/confined-entries"))

    def test_entrant_counted_once_and_permit_window(self) -> None:
        # Hand calc: CE-2979 puts Ann2979+Bob2979 inside (2). The
        # same person cannot be inside twice, an entry outside the
        # permit window 08:00-16:00 is refused, and restoring a
        # withdrawn open entry over a live re-entry is refused, so
        # the headcount never doubles.
        self.post_ok("/confined-entries", self.entry())
        self.post_refused(
            "/confined-entries",
            self.entry(entry_id="CE-DUP2979", entrants="ann2979"),
            "already inside",
        )
        self.post_refused(
            "/confined-entries",
            self.entry(
                entry_id="CE-LATE2979",
                entrants="Zed2979",
                entered_at="2027-01-11 17:00",
            ),
            "permit window",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(1,)])
        pk = self.sql("SELECT id FROM confined_entries")[0][0]
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "withdraw", "reason": "wrong log2979"},
        )
        self.post_ok(
            "/confined-entries",
            self.entry(entry_id="CE-AGAIN2979", entrants="Ann2979"),
        )
        self.post_refused(
            f"/confined-entries/{pk}",
            {"form": "restore", "reason": "undo2979"},
            "already inside",
        )
        self.assertIn("inside now: 1", self.get_ok("/confined-entries"))


if __name__ == "__main__":
    unittest.main()
