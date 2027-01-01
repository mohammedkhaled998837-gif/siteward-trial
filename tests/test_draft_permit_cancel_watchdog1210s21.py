"""A draft permit can be cancelled; it was never issued, so not closed.

Hand numbers first (today 2027-01-11, site Alpha121021 opened
2026-12-01, window 2027-01-11T08:00..16:00):
- Import CS-121021 confined_space draft, HW-121021 hot_work
  draft, EL-121021 electrical open: 3 permits stand.
- Closing CS-121021 at 09:00 is refused naming its draft state;
  it stays draft.
- Cancelling CS-121021 at 2027-01-11T09:00 stands:
  cancelled_retained (cancelled before entry), closed_at kept.
- Cancelling HW-121021 at 09:05 stands: cancelled.
- Control: cancelling open EL-121021 at 09:10 stands: cancelled.
- End states: cancelled_retained 1, cancelled 2, draft 0.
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
        f"{pid},{ptype},Alpha121021,Tank 121021,OWN121021,Dan121021,"
        f"2027-01-11T08:00,2027-01-11T16:00,{state},Ann121021,"
        f"{controls},,\n"
    )


class DraftPermitCancelTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {"company_name": "Draft121021 Co", "import_date_format": "DMY"},
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha121021",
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
            "Ann121021,Ann121021,Fitter,Alpha121021,2026-01-05,"
            "2000-01-01,F,employee,yes\n"
        )
        _status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster121021.csv", roster.encode())},
        )
        confirm = re.search(r"/import/confirm/(\d+)", body)
        if confirm:
            self.post_ok(f"/import/confirm/{confirm.group(1)}", {})
        self.post_ok("/companies", {"name": "OWN121021", "kind": "subcontractor"})
        csv_text = HEADER + "".join(
            [
                permit_row(
                    "CS-121021",
                    "confined_space",
                    "draft",
                    "attendant Cara121021; rescue team on call",
                ),
                permit_row("HW-121021", "hot_work", "draft", "fire watch Eve121021"),
                permit_row("EL-121021", "electrical", "open", "locks on"),
            ]
        )
        status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits121021.csv", csv_text.encode())},
        )
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT permit_id, state FROM permits ORDER BY permit_id"),
            [
                ("CS-121021", "draft"),
                ("EL-121021", "open"),
                ("HW-121021", "draft"),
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

    def pk(self, permit_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM permits WHERE permit_id='{permit_id}'")[0][0]
        )

    def test_draft_cancel_stands_close_refused(self) -> None:
        _s, _h, body = self.c.post(
            f"/permits/{self.pk('CS-121021')}/close",
            {"closed_at": "2027-01-11T09:00", "reason": "Done121021"},
        )
        self.assertIn("draft", body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE permit_id='CS-121021'"),
            [("draft",)],
        )

        self.post_ok(
            f"/permits/{self.pk('CS-121021')}/cancel",
            {
                "cancelled_at": "2027-01-11T09:00",
                "reason": "Work called off121021",
            },
        )
        self.post_ok(
            f"/permits/{self.pk('HW-121021')}/cancel",
            {
                "cancelled_at": "2027-01-11T09:05",
                "reason": "Work called off121021",
            },
        )
        self.post_ok(
            f"/permits/{self.pk('EL-121021')}/cancel",
            {
                "cancelled_at": "2027-01-11T09:10",
                "reason": "Work called off121021",
            },
        )
        self.assertEqual(
            self.sql(
                "SELECT permit_id, state, closed_at FROM permits ORDER BY permit_id"
            ),
            [
                ("CS-121021", "cancelled_retained", "2027-01-11T09:00"),
                ("EL-121021", "cancelled", "2027-01-11T09:10"),
                ("HW-121021", "cancelled", "2027-01-11T09:05"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
