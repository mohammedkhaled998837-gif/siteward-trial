"""Extending a permit after its entered end has passed.

Hand calculation first (setup today 2027-01-08):
- PT-1210S10 ends 2027-01-09T16:00. On 2027-01-11 it is
  expired-unclosed 2 days past its end; extending it then to
  2027-01-14T16:00 would retroactively cover 2027-01-10 and
  2027-01-11, when no permit authorized the work. Refused
  naming the permit, its old end and today; the stored end
  stays 2027-01-09T16:00 and no extended event is recorded.
- PT2-1210S10 ends 2027-01-11T16:00, today itself: extending
  it on 2027-01-11 to 2027-01-13T16:00 stands, one extended
  event.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class PermitExtendExpiredTests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 8)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Extend1210S10 Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla1210S10",
                "safety_manager_since": "2026-01-01",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S10",
                "opened_date": "2026-12-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "is_establishment": "1",
            },
        )
        self.post_ok("/companies", {"name": "Steel1210S10", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E1210S10,Sara1210S10,Operator,Alpha1210S10,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, ends_at in (
            ("PT-1210S10", "2027-01-09T16:00"),
            ("PT2-1210S10", "2027-01-11T16:00"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit_id,
                    "type": "lifting",
                    "site": "Alpha1210S10",
                    "location": "Bay 1210S10",
                    "company_id": "Steel1210S10",
                    "issued_by": "Lead1210S10",
                    "starts_at": "2027-01-08T08:00",
                    "ends_at": ends_at,
                    "workers": "E1210S10",
                    "controls": "lift director present",
                    "work_ended_at": "",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def sql(self, query: str) -> list[tuple[object, ...]]:
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(query).fetchall()
        finally:
            conn.close()

    def pk(self, permit_id: str) -> int:
        return int(
            self.sql(f"SELECT id FROM permits WHERE permit_id='{permit_id}'")[0][0]
        )

    def test_expired_permit_cannot_be_extended_ending_today_can(self) -> None:
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        _status, _h, body = self.c.post(
            f"/permits/{self.pk('PT-1210S10')}/extend",
            {
                "ends_at": "2027-01-14T16:00",
                "reason": "work1210S10 ran over, issuer extended late",
            },
        )
        self.assertIn("PT-1210S10", body)
        self.assertIn("2027-01-09T16:00", body)
        self.assertIn("2027-01-11", body)
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE permit_id='PT-1210S10'"),
            [("2027-01-09T16:00",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(0,)],
        )
        status, _h, body = self.c.post(
            f"/permits/{self.pk('PT2-1210S10')}/extend",
            {
                "ends_at": "2027-01-13T16:00",
                "reason": "work1210S10 continues, issuer extended",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))
        self.assertEqual(
            self.sql("SELECT ends_at FROM permits WHERE permit_id='PT2-1210S10'"),
            [("2027-01-13T16:00",)],
        )
        self.assertEqual(
            self.sql("SELECT COUNT(*) FROM permit_events WHERE event='extended'"),
            [(1,)],
        )


if __name__ == "__main__":
    unittest.main()
