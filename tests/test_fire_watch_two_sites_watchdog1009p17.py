"""A fire watcher cannot keep watches at two sites at once.

Hand calculation first (today pinned 2027-01-11): sites
Alpha1009P17 and Beta1009P17 opened 2026-12-01; hot-work permits
HW-A1009P17 and HW-C1009P17 at Alpha, HW-B1009P17 at Beta, all
2027-01-07T08:00 to 2027-01-10T16:00.
- Watch A Mona1009P17 ended 2027-01-08 15:00 + 60 = until 16:00,
  live 1.
- Watch B at Beta, watcher respelled, ended 15:30 + 60 = 16:30,
  overlaps A at a different site: refused, live stays 1.
- Watch C at Alpha, Mona1009P17 ended 15:30: same site, stands,
  live 2. Correct C to Omar1009P17, withdraw A (live 1), then B
  at Beta stands (live 2).
- Restore A overlaps B at a different site: refused, A withdrawn,
  live 2. Correct B to Petra1009P17, restore A stands, live 3.
- Correct B back to Mona1009P17 overlaps A: refused, B stays
  Petra1009P17, live 3.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchTwoSites1009P17Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok("/settings", {"import_date_format": "DMY"})
        for name in ("Alpha1009P17", "Beta1009P17"):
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
        self.post_ok("/companies", {"name": "Steel1009P17", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\n"
            b"E11009P17,Sara1009P17,Operator,Alpha1009P17,2025-01-01,employee\n"
            b"E21009P17,Tom1009P17,Operator,Beta1009P17,2025-01-01,employee\n"
            b"E31009P17,Umar1009P17,Operator,Alpha1009P17,2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit, site, worker in (
            ("HW-A1009P17", "Alpha1009P17", "E11009P17"),
            ("HW-B1009P17", "Beta1009P17", "E21009P17"),
            ("HW-C1009P17", "Alpha1009P17", "E31009P17"),
        ):
            self.post_ok(
                "/permits",
                {
                    "permit_id": permit,
                    "type": "hot_work",
                    "site": site,
                    "location": f"Bay{permit}",
                    "company_id": "Steel1009P17",
                    "issued_by": "Lead1009P17",
                    "starts_at": "2027-01-07T08:00",
                    "ends_at": "2027-01-10T16:00",
                    "workers": worker,
                    "controls": "fire watch named1009P17",
                    "work_ended_at": "",
                },
            )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def refused(self, path: str, fields: dict[str, str], *needles: str) -> None:
        _status, _h, body = self.c.post(path, fields)
        for needle in needles:
            self.assertIn(needle, body)

    def live(self) -> int:
        return int(
            self.sql("SELECT COUNT(*) FROM fire_watches WHERE withdrawn=0")[0][0]
        )

    def watch_pk(self, permit: str) -> int:
        return int(
            self.sql(
                "SELECT fw.id FROM fire_watches fw JOIN permits p "
                "ON p.id=fw.permit_pk WHERE p.permit_id=?",
                (permit,),
            )[0][0]
        )

    def log_watch(self, permit: str, watcher: str, ended: str) -> None:
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": permit,
                "watcher": watcher,
                "work_ended_at": ended,
                "watch_minutes": "60",
            },
        )

    def correct_watcher(self, permit: str, watcher: str, ended: str) -> dict[str, str]:
        return {
            "form": "correct",
            "watcher": watcher,
            "work_ended_at": ended,
            "watch_minutes": "60",
            "reason": "roster names the real watcher1009P17",
            "actor": "Lead1009P17",
            "event_date": "2027-01-11",
        }

    def event(self, form: str) -> dict[str, str]:
        return {
            "form": form,
            "reason": "entered at the wrong gate1009P17",
            "actor": "Lead1009P17",
            "event_date": "2027-01-11",
        }

    def test_watcher_at_two_sites_refused(self) -> None:
        self.log_watch("HW-A1009P17", "Mona1009P17", "2027-01-08 15:00")
        self.assertEqual(self.live(), 1)

        self.refused(
            "/fire-watch",
            {
                "permit_id": "HW-B1009P17",
                "watcher": "mona1009p17",
                "work_ended_at": "2027-01-08 15:30",
                "watch_minutes": "60",
            },
            "HW-A1009P17",
            "Alpha1009P17",
            "2027-01-08 15:00",
            "2027-01-08 16:00",
        )
        self.assertEqual(self.live(), 1)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(1,)])

        self.log_watch("HW-C1009P17", "Mona1009P17", "2027-01-08 15:30")
        self.assertEqual(self.live(), 2)

        c_pk = self.watch_pk("HW-C1009P17")
        self.post_ok(
            f"/fire-watch/{c_pk}",
            self.correct_watcher("HW-C1009P17", "Omar1009P17", "2027-01-08 15:30"),
        )
        a_pk = self.watch_pk("HW-A1009P17")
        self.post_ok(f"/fire-watch/{a_pk}", self.event("withdraw"))
        self.assertEqual(self.live(), 1)

        self.log_watch("HW-B1009P17", "Mona1009P17", "2027-01-08 15:30")
        self.assertEqual(self.live(), 2)

        self.refused(
            f"/fire-watch/{a_pk}",
            self.event("restore"),
            "HW-B1009P17",
            "Beta1009P17",
        )
        self.assertEqual(self.live(), 2)
        self.assertEqual(
            self.sql("SELECT withdrawn FROM fire_watches WHERE id=?", (a_pk,)),
            [(1,)],
        )

        b_pk = self.watch_pk("HW-B1009P17")
        self.post_ok(
            f"/fire-watch/{b_pk}",
            self.correct_watcher("HW-B1009P17", "Petra1009P17", "2027-01-08 15:30"),
        )
        self.post_ok(f"/fire-watch/{a_pk}", self.event("restore"))
        self.assertEqual(self.live(), 3)

        self.refused(
            f"/fire-watch/{b_pk}",
            self.correct_watcher("HW-B1009P17", "Mona1009P17", "2027-01-08 15:30"),
            "HW-A1009P17",
            "Alpha1009P17",
        )
        self.assertEqual(self.live(), 3)
        self.assertEqual(
            self.sql(
                "SELECT p.permit_id, fw.watcher FROM fire_watches fw "
                "JOIN permits p ON p.id=fw.permit_pk WHERE fw.withdrawn=0 "
                "ORDER BY p.permit_id"
            ),
            [
                ("HW-A1009P17", "Mona1009P17"),
                ("HW-B1009P17", "Petra1009P17"),
                ("HW-C1009P17", "Omar1009P17"),
            ],
        )
