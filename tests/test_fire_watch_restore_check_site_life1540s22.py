"""Fire watch restored reviving a check dated after site closed.

Hand numbers first (today 2027-01-11): Alpha1540S22 opened
2026-12-01; hot-work permit HW-A1540S22, work ended 2027-01-07
23:30, watch 120 minutes until 2027-01-08 01:30, standing check
2027-01-08 01:00 clear. Withdraw the watch, then close
Alpha1540S22 on 2027-01-07: that stands, because the withdrawn
watch does not block closure. Restoring the watch is refused
naming the check 2027-01-08 01:00, Alpha1540S22 and its closure
2027-01-07; the watch stays withdrawn, live watches 0, because
recording that check at a site closed 2027-01-07 is refused at
the check door. Control: Beta1540S22, work ended 2027-01-07
23:30, check 2027-01-07 23:45, withdrawn, site closed
2027-01-07; restore stands and live watches at Beta1540S22 = 1.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchRestoreCheckSiteLife1540s22Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        for name in ("Alpha1540S22", "Beta1540S22"):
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
        self.post_ok("/companies", {"name": "Steel1540S22", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E11540S22,Sara1540S22,Operator,Alpha1540S22,2025-01-01,employee\n"
            b"E21540S22,Tom1540S22,Operator,Beta1540S22,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit, site, worker in (
            ("HW-A1540S22", "Alpha1540S22", "E11540S22"),
            ("HW-B1540S22", "Beta1540S22", "E21540S22"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit,
                    "type": "hot_work",
                    "site": site,
                    "location": f"Bay{permit}",
                    "company_id": "Steel1540S22",
                    "issued_by": "Lead1540S22",
                    "starts_at": "2027-01-07T08:00",
                    "ends_at": "2027-01-07T23:59",
                    "workers": worker,
                    "controls": "fire watch named1540S22",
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

    def watch_with_check(self, tag: str, site_id: str, checked_at: str) -> int:
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": f"HW-{tag}1540S22",
                "watcher": "Mona1540S22",
                "work_ended_at": "2027-01-07 23:30",
                "watch_minutes": "120",
            },
        )
        watch_pk = int(
            self.sql(
                "SELECT fw.id FROM fire_watches fw JOIN permits p "
                f"ON p.id=fw.permit_pk WHERE p.permit_id='HW-{tag}1540S22'"
            )[0][0]
        )
        self.post_ok(
            f"/fire-watch/{watch_pk}",
            {
                "form": "record_check",
                "checked_at": checked_at,
                "checked_by": "Mona1540S22",
                "result": "clear",
                "note": "",
            },
        )
        self.post_ok(
            f"/fire-watch/{watch_pk}",
            {
                "form": "withdraw",
                "reason": "entered twice1540s22",
                "actor": "Dana1540S22",
                "event_date": "2027-01-10",
            },
        )
        self.post_ok(
            f"/sites/{site_id}/close",
            {"closed_date": "2027-01-07", "closure_reason": "work finished1540s22"},
        )
        return watch_pk

    def restore(self, watch_pk: int) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/fire-watch/{watch_pk}",
            {
                "form": "restore",
                "reason": "roster confirmed1540s22",
                "actor": "Dana1540S22",
                "event_date": "2027-01-11",
            },
        )
        return status, str(body)

    def test_restore_reviving_check_after_site_closed_refused(self) -> None:
        watch_pk = self.watch_with_check("A", "1", "2027-01-08 01:00")
        status, body = self.restore(watch_pk)
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        self.assertIn("2027-01-08 01:00", body)
        self.assertIn("Alpha1540S22", body)
        self.assertIn("2027-01-07", body)
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM fire_watches fw JOIN permits p "
                "ON p.id=fw.permit_pk WHERE p.site='Alpha1540S22' "
                "AND fw.withdrawn=0"
            ),
            [(0,)],
        )

        watch_pk = self.watch_with_check("B", "2", "2027-01-07 23:45")
        status, body = self.restore(watch_pk)
        self.assertTrue(status.startswith(("200", "303")), (status, body[-400:]))
        self.assertEqual(
            self.sql(
                "SELECT COUNT(*) FROM fire_watches fw JOIN permits p "
                "ON p.id=fw.permit_pk WHERE p.site='Beta1540S22' "
                "AND fw.withdrawn=0"
            ),
            [(1,)],
        )
