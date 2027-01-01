"""Confined entry restored after its site closed is refused.

Hand calculation first (today 2027-01-11): Alpha0825E1 opened
2026-12-01, permit CS-A0825E1 2027-01-07T08:00 to
2027-01-10T16:00, entry CE-A0825E1 entered 2027-01-09 09:00
(Ann0825E1;Bob0825E1 inside 2), live entries 1. Withdraw it:
live 0. Close Alpha0825E1 on 2027-01-08. Restore is refused
naming Alpha0825E1 and 2027-01-08 (entered after closure);
entry stays withdrawn, live 0. Control Beta0825E1, entry
CE-B0825E1 entered 2027-01-07 09:00, withdrawn, Beta0825E1
closed 2027-01-08, restore stands: live entries 1.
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


class ConfinedRestoreSiteLifeWatchdog0825e1Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Confined0825E1 Co", "import_date_format": "DMY"},
        )
        for name in ("Alpha0825E1", "Beta0825E1"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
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
            "Ann0825E1,Ann0825E1,Fitter,Alpha0825E1,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob0825E1,Bob0825E1,Fitter,Alpha0825E1,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
            "Omar0825E1,Omar0825E1,Fitter,Beta0825E1,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
            "Layla0825E1,Layla0825E1,Fitter,Beta0825E1,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster0825e1.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        for permit_id, site, workers in (
            ("CS-A0825E1", "Alpha0825E1", "Ann0825E1;Bob0825E1"),
            ("CS-B0825E1", "Beta0825E1", "Omar0825E1;Layla0825E1"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "confined_space",
                    "site": site,
                    "location": "Tank 40825",
                    "company_id": "OWN",
                    "issued_by": "Dan0825E1",
                    "starts_at": "2027-01-07T08:00",
                    "ends_at": "2027-01-10T16:00",
                    "workers": workers,
                    "controls": "attendant Cara0825E1; rescue team on call",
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

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        for needle in needles:
            self.assertIn(needle, body)

    def entry(
        self, entry_id: str, permit_id: str, entrants: str, entered: str
    ) -> dict[str, str]:
        return {
            "entry_id": entry_id,
            "permit_id": permit_id,
            "space": "Tank 40825",
            "entrants": entrants,
            "attendant": "Cara0825E1",
            "entry_supervisor": "Dan0825E1",
            "entered_at": entered,
            "rescue": "Rescue team0825e1, radio channel 3",
            "readings": f"oxygen,20.9,at_least,19.5,%,Eve0825E1,{entered[:10]} 08:55",
            "notes": "",
        }

    def cancel_permit(self, permit_id: str) -> None:
        # Closing a site before a standing permit ends is
        # refused (7d370c7c); cancel the permit on 2027-01-08
        # first so the closure itself can stand.
        pk = self.sql(f"SELECT id FROM permits WHERE permit_id='{permit_id}'")[0][0]
        self.post_ok(
            f"/permits/{pk}/cancel",
            {
                "reason": "site closing0825e1",
                "actor": "Dan0825E1",
                "cancelled_at": "2027-01-08T16:00",
            },
        )

    def live(self) -> list[tuple[Any, ...]]:
        return self.sql("SELECT COUNT(*) FROM confined_entries WHERE NOT withdrawn")

    def test_restore_after_site_closed_refused(self) -> None:
        self.post_ok(
            "/confined-entries",
            self.entry(
                "CE-A0825E1", "CS-A0825E1", "Ann0825E1;Bob0825E1", "2027-01-09 09:00"
            ),
        )
        self.assertEqual(self.live(), [(1,)])
        pk_a = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-A0825E1'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk_a}",
            {"form": "exit", "exited_at": "2027-01-09 10:00", "actor": "Cara0825E1"},
        )
        self.post_ok(
            f"/confined-entries/{pk_a}",
            {"form": "withdraw", "reason": "entered twice0825e1"},
        )
        self.assertEqual(self.live(), [(0,)])
        self.cancel_permit("CS-A0825E1")
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e1"},
        )
        self.refused(
            f"/confined-entries/{pk_a}",
            {"form": "restore", "reason": "entry confirmed0825e1"},
            "Alpha0825E1",
            "2027-01-08",
        )
        self.assertEqual(self.live(), [(0,)])
        self.assertEqual(
            self.sql(
                "SELECT withdrawn FROM confined_entries WHERE entry_id='CE-A0825E1'"
            ),
            [(1,)],
        )
        self.post_ok(
            "/confined-entries",
            self.entry(
                "CE-B0825E1", "CS-B0825E1", "Omar0825E1;Layla0825E1", "2027-01-07 09:00"
            ),
        )
        pk_b = self.sql("SELECT id FROM confined_entries WHERE entry_id='CE-B0825E1'")[
            0
        ][0]
        self.post_ok(
            f"/confined-entries/{pk_b}",
            {"form": "exit", "exited_at": "2027-01-07 10:00", "actor": "Cara0825E1"},
        )
        self.post_ok(
            f"/confined-entries/{pk_b}",
            {"form": "withdraw", "reason": "entered twice0825e1"},
        )
        self.cancel_permit("CS-B0825E1")
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished0825e1"},
        )
        self.post_ok(
            f"/confined-entries/{pk_b}",
            {"form": "restore", "reason": "entry confirmed0825e1"},
        )
        self.assertEqual(self.live(), [(1,)])


if __name__ == "__main__":
    unittest.main()
