"""Confined entry left unclosed past permit end on Today.

Hand calculation first (today 2027-01-11):
- Permit CS-2400 ends 2027-01-09T16:00; entry CE-2400 entered
  2027-01-09 09:00, Ann2400+Bob2400 inside, no exit recorded.
  2027-01-11 minus 2027-01-09 = 2 days past permit end, still
  unclosed: Today names entry, space, entrants, permit end and
  the 2 days, and reopening the app keeps it there.
- Entry CE-2401 today on a permit ending 2027-01-11T16:00 is
  open but not past its end: not in the overdue card.
- Recording CE-2400's exit 2027-01-11 08:00 clears the card.
"""

import os
import re
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class ConfinedOpenMorningWd2400Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.today = date(2027, 1, 9)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: self.today))
        self.post_ok(
            "/settings",
            {"company_name": "Confined2400 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Tank Farm2400",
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
            "Ann2400,Ann2400,Fitter,Tank Farm2400,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
            "Bob2400,Bob2400,Fitter,Tank Farm2400,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
            "Zed2400,Zed2400,Fitter,Tank Farm2400,2026-01-05,"
            "2000-01-01,M,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster2400.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        for pid, starts, ends in (("CS-2400", "2027-01-09T08:00", "2027-01-09T16:00"),):
            self.post_ok(
                "/permits",
                {
                    "permit_id": pid,
                    "type": "confined_space",
                    "site": "Tank Farm2400",
                    "location": "Tank 42400",
                    "company_id": "OWN",
                    "issued_by": "Dan2400",
                    "starts_at": starts,
                    "ends_at": ends,
                    "workers": "Ann2400;Bob2400",
                    "controls": "attendant Sara2400; rescue team on call",
                    "work_ended_at": "",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def get_ok(self, path: str, client: Client | None = None) -> str:
        status, _h, body = (client or self.c).request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def entry(self, entry_id: str, permit_id: str, entered: str, who: str) -> None:
        self.post_ok(
            "/confined-entries",
            {
                "entry_id": entry_id,
                "permit_id": permit_id,
                "space": "Tank 42400",
                "entrants": who,
                "attendant": "Sara2400",
                "entry_supervisor": "Dan2400",
                "entered_at": entered,
                "rescue": "Rescue team2400, radio channel 3",
                "readings": (
                    "oxygen,20.9,at_least,19.5,%,Eve2400," + entered[:10] + " 08:55"
                ),
                "notes": "",
            },
        )

    def test_open_past_permit_end_stays_on_today_until_exit(self) -> None:
        self.entry("CE-2400", "CS-2400", "2027-01-09 09:00", "Ann2400;Bob2400")
        conn = sqlite3.connect(self.db)
        pk0 = conn.execute(
            "SELECT id FROM confined_entries WHERE entry_id='CE-2400'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/confined-entries/{pk0}",
            {
                "form": "attendant",
                "attendant": "Omar2400",
                "reason": "Sara2400 shift ended",
            },
        )
        detail = self.get_ok(f"/confined-entries/{pk0}")
        self.assertIn("Omar2400", detail)
        self.assertIn("Sara2400 shift ended", detail)
        self.today = date(2027, 1, 11)
        self.post_ok(
            "/permits",
            {
                "permit_id": "CS-2401",
                "type": "confined_space",
                "site": "Tank Farm2400",
                "location": "Tank 42400",
                "company_id": "OWN",
                "issued_by": "Dan2400",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "Zed2400",
                "controls": "attendant Sara2400; rescue team on call",
                "work_ended_at": "",
            },
        )
        self.entry("CE-2401", "CS-2401", "2027-01-11 09:00", "Zed2400")

        entries = self.get_ok("/confined-entries")
        self.assertIn("CE-2400", entries)
        self.assertIn("inside now: 3", entries)
        today = self.get_ok("/")
        self.assertIn("Confined-space entries open past permit end", today)
        card = today.split("Confined-space entries open past permit end", 1)[1]
        card = card.split("</div>", 1)[0]
        for needle in (
            "CE-2400",
            "Tank 42400",
            "Ann2400",
            "Bob2400",
            "2027-01-09T16:00",
            "2 days",
            "still unclosed",
            "Omar2400",
        ):
            self.assertIn(needle, card)
        self.assertNotIn("CE-2401", card)

        reopened = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("CE-2400", self.get_ok("/", reopened))

        conn = sqlite3.connect(self.db)
        pk = conn.execute(
            "SELECT id FROM confined_entries WHERE entry_id='CE-2400'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/confined-entries/{pk}",
            {"form": "exit", "exited_at": "2027-01-11 08:00", "actor": "Omar2400"},
        )
        today = self.get_ok("/")
        card = today.split("Confined-space entries open past permit end", 1)[1]
        self.assertNotIn("CE-2400", card.split("</div>", 1)[0])


if __name__ == "__main__":
    unittest.main()
