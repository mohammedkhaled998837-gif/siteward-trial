"""Confined entry reopened after its permit window ended refused.

Hand numbers first: today starts 2027-01-10. Alpha1646S6 permit
CS-A1646S6 runs 2027-01-10T08:00-16:00; entry CE-A1646S6 at 09:00
puts Ann1646S6 and Bob1646S6 inside (2), exit 10:30 leaves 0;
entry CE2-A1646S6 at 11:05 is withdrawn while open (live inside
0). Beta1646S6 permit CS-B1646S6 runs 2027-01-10T08:00 to
2027-01-11T16:00; entry CE-B1646S6 2027-01-10 09:00, exit 10:30.
Today moves to 2027-01-11: reopening CE-A1646S6 is refused naming
CS-A1646S6, CE-A1646S6 and the 2027-01-10 end, because it would
put 2 people back inside outside the permit window; its exit
stays 2027-01-10 10:30 and live inside stays 0. Restoring the
still-open CE2-A1646S6 is refused the same way and it stays
withdrawn. Reopening CE-B1646S6 stands, its window still running
to 2027-01-11T16:00; live inside becomes 2.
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


class ConfinedReopenPermitWindowEndedMain1646Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = [date(2027, 1, 10)]
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today[0]))
        self.post_ok(
            "/settings",
            {"company_name": "Alpha1646S6 Co", "import_date_format": "DMY"},
        )
        for name in ("Alpha1646S6", "Beta1646S6"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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
            "Ann1646S6,Ann1646S6,Fitter,Alpha1646S6,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob1646S6,Bob1646S6,Fitter,Alpha1646S6,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
            "Cat1646S6,Cat1646S6,Fitter,Beta1646S6,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Dan1646S6,Dan1646S6,Fitter,Beta1646S6,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster1646s6.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.assertEqual(self.sql("SELECT COUNT(*) FROM workers"), [(4,)])
        self.post_ok("/companies", {"name": "OWN1646S6", "kind": "subcontractor"})
        self.permit(
            "CS-A1646S6", "Alpha1646S6", "2027-01-10T16:00", "Ann1646S6;Bob1646S6"
        )
        self.permit(
            "CS-B1646S6", "Beta1646S6", "2027-01-11T16:00", "Cat1646S6;Dan1646S6"
        )
        self.entry("CE-A1646S6", "CS-A1646S6", "Ann1646S6;Bob1646S6", "09:00")
        self.entry("CE-B1646S6", "CS-B1646S6", "Cat1646S6;Dan1646S6", "09:00")
        self.assertEqual(
            self.sql("SELECT id, entry_id FROM confined_entries ORDER BY id"),
            [(1, "CE-A1646S6"), (2, "CE-B1646S6")],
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

    def permit(self, permit_id: str, site: str, ends_at: str, workers: str) -> None:
        self.post_ok(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "confined_space",
                "site": site,
                "location": "Tank 1646S6",
                "company_id": "OWN1646S6",
                "issued_by": "Eve1646S6",
                "starts_at": "2027-01-10T08:00",
                "ends_at": ends_at,
                "workers": workers,
                "controls": "attendant Fay1646S6; rescue team on call",
                "work_ended_at": "",
            },
        )

    def entry(self, entry_id: str, permit_id: str, entrants: str, at: str) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": permit_id,
                "space": "Tank 1646S6",
                "entrants": entrants,
                "attendant": "Fay1646S6",
                "entry_supervisor": "Eve1646S6",
                "entered_at": f"2027-01-10 {at}",
                "rescue": "Rescue team1646S6, radio channel 3",
                "readings": (
                    "oxygen,20.9,at_least,19.5,%,Gil1646S6,2027-01-10 08:55"
                    if at == "09:00"
                    else "oxygen,20.9,at_least,19.5,%,Gil1646S6,2027-01-10 11:00"
                ),
                "notes": "",
            },
        )

    def live_inside(self) -> int:
        return int(
            self.sql(
                "SELECT COUNT(*) FROM confined_entries "
                "WHERE withdrawn=0 AND exited_at=''"
            )[0][0]
        )

    def test_reopen_and_restore_open_refused_after_permit_window(self) -> None:
        # Entry pks in creation order: 1 Alpha, 2 Beta, 3 Alpha second.
        self.post_ok(
            "/confined-entries/1",
            {"form": "exit", "exited_at": "2027-01-10 10:30", "actor": "Fay1646S6"},
        )
        self.post_ok(
            "/confined-entries/2",
            {"form": "exit", "exited_at": "2027-01-10 10:30", "actor": "Fay1646S6"},
        )
        self.entry("CE2-A1646S6", "CS-A1646S6", "Ann1646S6;Bob1646S6", "11:05")
        self.post_ok(
            "/confined-entries/3",
            {"form": "withdraw", "reason": "logged in error1646s6"},
        )
        self.assertEqual(self.live_inside(), 0)

        self.today[0] = date(2027, 1, 11)
        status, _h, body = self.c.post(
            "/confined-entries/1",
            {"form": "reopen", "reason": "fix the exit time1646s6"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("CS-A1646S6", body)
        self.assertIn("CE-A1646S6", body)
        self.assertIn("2027-01-10", body)
        self.assertEqual(
            self.sql("SELECT exited_at FROM confined_entries WHERE id=1"),
            [("2027-01-10 10:30",)],
        )
        self.assertEqual(self.live_inside(), 0)

        status, _h, body = self.c.post(
            "/confined-entries/3",
            {"form": "restore", "reason": "entry stands1646s6"},
        )
        self.assertFalse(status.startswith("303"), (status, body[-400:]))
        self.assertIn("CS-A1646S6", body)
        self.assertIn("CE2-A1646S6", body)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM confined_entries WHERE id=3"), [(1,)]
        )
        self.assertEqual(self.live_inside(), 0)

        status, _h, body = self.c.post(
            "/confined-entries/2",
            {"form": "reopen", "reason": "fix the exit time1646s6"},
        )
        self.assertTrue(status.startswith("303"), (status, body[-400:]))
        self.assertEqual(self.live_inside(), 1)
        self.assertEqual(
            self.sql("SELECT exited_at FROM confined_entries WHERE id=2"), [("",)]
        )
