"""Standing permit window crossing its site's closure (main1115s2).

Hand calculation first (today 2027-01-11): Alpha1115S2 opened
2026-12-01, closed 2027-01-08. PT-1115S2 starts 2027-01-06T08:00
ends 2027-01-09T16:00, 1 day after closure: issuing it is refused
naming Alpha1115S2, 2027-01-08 and 2027-01-09, permits stored 0,
as extending a permit to that end already is. Ending
2027-01-08T16:00, the closure day itself, stands open 1. A
historical closed permit over the same window, closed_at
2027-01-09T15:00, still imports as closed: it started before
closure and the work happened. Beta1115S2 still open with
PT-1115S2B ending 2027-01-09T16:00 open: closing Beta effective
2027-01-08 is refused naming "permit end 2027-01-09" and Beta
stays open; closing effective 2027-01-09 stands. Gamma1115S2's
same-window permit cancelled 2027-01-07 does not block closing
Gamma effective 2027-01-08.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitEndSiteClosureMain1115S2Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Permit1115S2 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla1115S2",
                "safety_manager_since": "2026-01-01",
            },
        )
        for name in ("Alpha1115S2", "Beta1115S2", "Gamma1115S2"):
            self.post_ok(
                "/sites",
                {
                    "name": name,
                    "opened_date": "2026-12-01",
                    "expected_duration": "one_year_or_longer",
                    "log_arrangement": "own_log",
                    "is_establishment": "1",
                },
            )
        self.post_ok("/companies", {"name": "Steel1115S2", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1115S2A,Sara1115S2,Operator,Alpha1115S2,2025-01-01,employee\n"
            b"E1115S2B,Omar1115S2,Operator,Beta1115S2,2025-01-01,employee\n"
            b"E1115S2C,Mona1115S2,Operator,Gamma1115S2,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.post_ok(
            "/sites/1/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1115s2"},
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def issue(
        self, permit_id: str, site: str, worker: str, ends: str
    ) -> tuple[str, str]:
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "electrical",
                "site": site,
                "location": "Bay 1115S2",
                "company_id": "Steel1115S2",
                "issued_by": "Lead1115S2",
                "starts_at": "2027-01-06T08:00",
                "ends_at": ends,
                "workers": worker,
                "controls": "locks1115s2",
                "work_ended_at": "",
            },
        )
        return str(status), str(body)

    def test_issue_ending_after_closure_refused_closure_day_stands(self) -> None:
        status, body = self.issue(
            "PT-1115S2", "Alpha1115S2", "E1115S2A", "2027-01-09T16:00"
        )
        self.assertFalse(status.startswith("303"), (status, body[-600:]))
        self.assertIn("Alpha1115S2", body)
        self.assertIn("2027-01-08", body)
        self.assertIn("2027-01-09", body)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM permits"), [(0,)])
        status, body = self.issue(
            "PT-1115S2", "Alpha1115S2", "E1115S2A", "2027-01-08T16:00"
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT ends_at, state FROM permits WHERE permit_id='PT-1115S2'"),
            [("2027-01-08T16:00", "open")],
        )
        text = (
            "permit_id,type,site,location,company_id,issued_by,"
            "starts_at,ends_at,state,workers,controls,closed_at,"
            "close_note\n"
            "PT-1115S2H,electrical,Alpha1115S2,Bay 1115S2,Steel1115S2,"
            "Lead1115S2,2027-01-06T08:00,2027-01-09T16:00,closed,"
            "E1115S2A,locks1115s2,2027-01-09T15:00,done1115s2\n"
        )
        _status, _h, body = self.c.post(
            "/permits/import",
            {"encoding": "utf-8"},
            files={"file": ("permits1115s2.csv", text.encode())},
        )
        self.assertIn("1 imported", body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE permit_id='PT-1115S2H'"),
            [("closed",)],
        )

    def test_closing_site_before_standing_permit_end_refused(self) -> None:
        status, body = self.issue(
            "PT-1115S2B", "Beta1115S2", "E1115S2B", "2027-01-09T16:00"
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        status, _h, body = self.c.post(
            "/sites/2/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1115s2"},
        )
        self.assertFalse(str(status).startswith("303"), (status, body[-600:]))
        self.assertIn("permit end 2027-01-09", body)
        self.assertEqual(self.sql("SELECT closed_date FROM sites WHERE id=2"), [("",)])
        self.post_ok(
            "/sites/2/close",
            {"closed_date": "2027-01-09", "closure_reason": "work finished1115s2"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=2"),
            [("2027-01-09",)],
        )

    def test_cancelled_permit_end_does_not_block_closure(self) -> None:
        status, body = self.issue(
            "PT-1115S2C", "Gamma1115S2", "E1115S2C", "2027-01-09T16:00"
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        permit_pk = self.sql("SELECT id FROM permits WHERE permit_id='PT-1115S2C'")[0][
            0
        ]
        self.post_ok(
            f"/permits/{permit_pk}/cancel",
            {"cancelled_at": "2027-01-07T09:00", "reason": "rain1115s2"},
        )
        self.post_ok(
            "/sites/3/close",
            {"closed_date": "2027-01-08", "closure_reason": "work finished1115s2"},
        )
        self.assertEqual(
            self.sql("SELECT closed_date FROM sites WHERE id=3"),
            [("2027-01-08",)],
        )


if __name__ == "__main__":
    unittest.main()
