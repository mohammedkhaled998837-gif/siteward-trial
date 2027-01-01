"""Draft permits authorize no confined entry or fire watch.

Hand numbers (today 2027-01-11, site Alpha12102 opened
2026-12-01): import CS-12102 (confined_space, draft) and
HW-12102 (hot_work, draft), both 2027-01-11T08:00..16:00, so
2 permits stand, both draft. A confined entry for 1 entrant
entered 09:00 and a fire watch ended 10:00 for 30 minutes
(until 10:30) against those drafts are refused naming the
permit and its draft state: confined_entries 0, inside 0,
fire_watches 0, watching 0. Controls against open permits
CS-12102B / HW-12102B stand: entries 1, inside 1, watches 1,
watching 1 until 10:30. The permit lifecycle is draft ->
issued (docs/training-permits-subcontractors.md), so a draft
was never issued and authorizes nobody inside and no hot work.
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

HEADER = (
    "permit_id,type,site,location,company_id,issued_by,"
    "starts_at,ends_at,state,workers,controls,closed_at,"
    "close_note\n"
)


def permit_row(pid: str, ptype: str, state: str, controls: str) -> str:
    return (
        f"{pid},{ptype},Alpha12102,Tank 12102,OWN12102,Dan12102,"
        f"2027-01-11T08:00,2027-01-11T16:00,{state},Ann12102,"
        f"{controls},,\n"
    )


class DraftPermitLogsTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Draft12102 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha12102",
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
            "Ann12102,Ann12102,Fitter,Alpha12102,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster12102.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN12102", "kind": "subcontractor"})
        csv_text = HEADER + "".join(
            [
                permit_row(
                    "CS-12102",
                    "confined_space",
                    "draft",
                    "attendant Cara12102; rescue team on call",
                ),
                permit_row("HW-12102", "hot_work", "draft", "fire watch Eve12102"),
                permit_row(
                    "CS-12102B",
                    "confined_space",
                    "open",
                    "attendant Cara12102; rescue team on call",
                ),
                permit_row("HW-12102B", "hot_work", "open", "fire watch Eve12102"),
            ]
        )
        status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits12102.csv", csv_text.encode())},
        )
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT permit_id, state FROM permits ORDER BY permit_id"),
            [
                ("CS-12102", "draft"),
                ("CS-12102B", "open"),
                ("HW-12102", "draft"),
                ("HW-12102B", "open"),
            ],
            body[-600:],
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

    def entry(self, permit_id: str) -> dict[str, str]:
        return {
            "entry_id": "CE-12102",
            "permit_id": permit_id,
            "space": "Tank 12102",
            "entrants": "Ann12102",
            "attendant": "Cara12102",
            "entry_supervisor": "Dan12102",
            "entered_at": "2027-01-11 09:00",
            "rescue": "Rescue team12102, radio channel 3",
            "readings": "oxygen,20.9,at_least,19.5,%,Eve12102,2027-01-11 08:55",
            "notes": "",
        }

    def watch(self, permit_id: str) -> dict[str, str]:
        return {
            "permit_id": permit_id,
            "watcher": "Eve12102",
            "work_ended_at": "2027-01-11 10:00",
            "watch_minutes": "30",
        }

    def test_draft_permits_refuse_entry_and_watch_open_stand(self) -> None:
        status, _h, body = self.c.post("/confined-entries", self.entry("CS-12102"))
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("CS-12102", body)
        self.assertIn("draft", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM confined_entries"), [(0,)])

        status, _h, body = self.c.post("/fire-watch", self.watch("HW-12102"))
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("HW-12102", body)
        self.assertIn("draft", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(0,)])

        self.post_ok("/confined-entries", self.entry("CS-12102B"))
        _s, _h, page = self.c.request("GET", "/confined-entries")
        self.assertIn("inside now: 1", page)
        self.post_ok("/fire-watch", self.watch("HW-12102B"))
        _s, _h, page = self.c.request("GET", "/fire-watch")
        self.assertIn("Watching:</b> 1", page)
        self.assertIn("2027-01-11 10:30", page)


if __name__ == "__main__":
    unittest.main()
