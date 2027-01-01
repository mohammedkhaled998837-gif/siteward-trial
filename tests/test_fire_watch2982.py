"""Hot-work fire watch log tied to permits (1926.352).

Hand calculation first (today 2027-04-15):
- HW1-2982 work ended 10:00, manager-entered watch 45 minutes,
  so watch until 10:45, watcher Mona2982.
- HW2-2982 work ended 09:30, watch 30 minutes, until 10:00.
- Check as of 11:00: overdue 2 (HW1 by 15, HW2 by 60 minutes),
  completed 0.
- Sign HW1 off at 10:50: completed 1, overdue 1.
- Signing HW2 off at 09:45 is before its until 10:00: refused.
- Correct HW2 minutes 30 -&gt; 90: until 11:00; check at 11:00
  overdue 0 (due exactly is not overdue).
"""

import csv
import io
import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatch2982Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 4, 15)))
        self.c.post("/settings", {"import_date_format": "DMY"})
        self.post_ok(
            "/sites",
            {
                "name": "Riverside Tower",
                "street_address": "1 Gate Way",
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
            "employee_id,full_name,job_title,site,hire_date,date_of_birth,sex,"
            "employment_type,day_to_day_supervised\n"
            "W03,Worker Three2982,Hand,Riverside Tower,2026-01-05,"
            "2001-07-08,F,employee,yes\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("r.csv", roster.encode())},
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])

    def tearDown(self) -> None:
        os.unlink(self.db)

    def sql(self, query: str, params: tuple[object, ...] = ()) -> list[tuple[Any, ...]]:
        conn = sqlite3.connect(self.db)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return rows

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))
        return str(body)

    def post_refused(self, path: str, fields: dict[str, str], needle: str) -> None:
        _s, _h, body = self.c.post(path, fields)
        self.assertIn(needle, body, (path, body[-600:]))

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-400:]))
        return str(body)

    def issue(self, permit_id: str, kind: str, ended: str) -> int:
        self.post_ok(
            "/permits",
            {
                "permit_id": permit_id,
                "type": kind,
                "site": "Riverside Tower",
                "location": f"Yard2982 {permit_id}",
                "company_id": "OWN2982",
                "issued_by": "Layla2982",
                "starts_at": "2027-04-15T08:00",
                "ends_at": "2027-04-15T16:00",
                "workers": "W03",
                "controls": "attendant named2982",
                "work_ended_at": ended,
            },
        )
        return int(
            self.sql("SELECT id FROM permits WHERE permit_id=?", (permit_id,))[0][0]
        )

    def watch(self, **over: str) -> dict[str, str]:
        fields = {
            "permit_id": "HW1-2982",
            "watcher": "Mona2982",
            "work_ended_at": "2027-04-15 10:00",
            "watch_minutes": "45",
        }
        fields.update(over)
        return fields

    def test_fire_watch_log_overdue_signoff_export(self) -> None:
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
        self.post_ok(
            "/companies",
            {
                "name": "OWN2982",
                "kind": "own",
                "contact": "c2982",
                "scope": "site work",
            },
        )
        hw1 = self.issue("HW1-2982", "hot_work", "2027-04-15T10:00")
        hw2 = self.issue("HW2-2982", "hot_work", "2027-04-15T09:30")
        self.issue("CF1-2982", "confined_space", "")

        # Refusals name the problem and store nothing.
        self.post_refused(
            "/fire-watch", self.watch(watch_minutes=""), "watch_minutes is empty"
        )
        self.post_refused("/fire-watch", self.watch(watch_minutes="0"), "watch_minutes")
        self.post_refused(
            "/fire-watch", self.watch(permit_id="CF1-2982"), "not a hot-work permit"
        )
        self.post_refused("/fire-watch", self.watch(permit_id="NOPE-2982"), "NOPE-2982")
        self.post_refused("/fire-watch", self.watch(watcher=""), "watcher is empty")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(0,)])

        self.post_ok("/fire-watch", self.watch())
        self.post_ok(
            "/fire-watch",
            self.watch(
                permit_id="HW2-2982",
                watcher="=SUM(A1)",
                work_ended_at="2027-04-15 09:30",
                watch_minutes="30",
            ),
        )
        # One standing log per permit: never counted twice.
        self.post_refused("/fire-watch", self.watch(), "already has a fire watch")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(2,)])

        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-04-15 11:00"}
        )
        self.assertIn("overdue watches: 2", body)
        self.assertIn("completed: 0", body)
        self.assertIn("2027-04-15 10:45", body)
        self.assertIn("15 minutes overdue", body)
        self.assertIn("60 minutes overdue", body)

        fw1 = self.sql("SELECT id FROM fire_watches WHERE permit_pk=?", (hw1,))[0][0]
        fw2 = self.sql("SELECT id FROM fire_watches WHERE permit_pk=?", (hw2,))[0][0]
        # Early sign-off refused naming the until moment.
        self.post_refused(
            f"/fire-watch/{fw2}",
            {
                "form": "complete",
                "completed_at": "2027-04-15 09:45",
                "completed_by": "Omar2982",
            },
            "2027-04-15 10:00",
        )
        # Permit cannot close while its log stands incomplete.
        self.post_refused(
            f"/permits/{hw2}/close",
            {"reason": "done2982", "closed_at": "2027-04-15T11:10"},
            "fire watch",
        )
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (hw2,)), [("open",)]
        )

        self.post_ok(
            f"/fire-watch/{fw1}",
            {
                "form": "complete",
                "completed_at": "2027-04-15 10:50",
                "completed_by": "Mona2982",
            },
        )
        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-04-15 11:00"}
        )
        self.assertIn("overdue watches: 1", body)
        self.assertIn("completed: 1", body)

        # Correct minutes with reason; old -> new stays visible.
        self.post_ok(
            f"/fire-watch/{fw2}",
            {
                "form": "correct",
                "watcher": "=SUM(A1)",
                "work_ended_at": "2027-04-15 09:30",
                "watch_minutes": "90",
                "reason": "manager extended2982",
                "actor": "Layla2982",
                "event_date": "2027-04-15",
            },
        )
        body = self.get_ok(f"/fire-watch/{fw2}")
        self.assertIn("30 -&gt; 90", body)
        self.assertIn("2027-04-15 11:00", body)
        body = self.post_ok(
            "/fire-watch", {"form": "check", "as_of": "2027-04-15 11:00"}
        )
        self.assertIn("overdue watches: 0", body)

        # Withdraw / restore with reason.
        self.post_ok(
            f"/fire-watch/{fw2}",
            {
                "form": "withdraw",
                "reason": "logged twice2982",
                "actor": "Layla2982",
                "event_date": "2027-04-15",
            },
        )
        body = self.get_ok("/fire-watch")
        self.assertIn("withdrawn: 1", body)
        self.post_ok(
            f"/fire-watch/{fw2}",
            {
                "form": "restore",
                "reason": "not a duplicate2982",
                "actor": "Layla2982",
                "event_date": "2027-04-15",
            },
        )

        # Complete HW2, then the permit closes.
        self.post_ok(
            f"/fire-watch/{fw2}",
            {
                "form": "complete",
                "completed_at": "2027-04-15 11:05",
                "completed_by": "Omar2982",
            },
        )
        self.post_ok(
            f"/permits/{hw2}/close",
            {"reason": "done2982", "closed_at": "2027-04-15T11:10"},
        )
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (hw2,)), [("closed",)]
        )

        body = self.get_ok("/fire-watch.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 3)
        self.assertIn("watch_until", rows[0])
        flat = [cell for row in rows for cell in row]
        self.assertIn("'=SUM(A1)", flat)
        self.assertIn("2027-04-15 10:45", flat)
        self.assertIn("completed", flat)

    def test_minutes_shape_and_far_until_never_500(self) -> None:
        self.c.post("/settings", {"hot_work_fire_watch_minutes": "30"})
        self.post_ok(
            "/companies",
            {"name": "OWN2982", "kind": "own", "contact": "c", "scope": "s"},
        )
        hw = self.issue("HW9-2982", "hot_work", "2027-04-15T10:00")
        # A superscript digit and a 5000-digit number are named
        # refusals, not a 500; nothing is stored.
        for minutes in ("\u00b2", "9" * 5000):
            self.post_refused(
                "/fire-watch",
                self.watch(permit_id="HW9-2982", watch_minutes=minutes),
                "watch_minutes",
            )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(0,)])
        # Work ended after today (pinned 2027-04-15) has not
        # happened: refused by name, nothing stored, never a 500.
        # Hand count: watches 0, screen Watching 0, CSV header only.
        self.post_refused(
            "/fire-watch",
            self.watch(
                permit_id="HW9-2982",
                work_ended_at="9999-12-31 23:59",
                watch_minutes="45",
            ),
            "work_ended_at 9999-12-31 is after today (2027-04-15)",
        )
        self.assertEqual(self.sql("SELECT COUNT(*) FROM fire_watches"), [(0,)])
        body = self.get_ok("/fire-watch")
        self.assertIn("Watching:</b> 0", body)
        body = self.get_ok("/fire-watch.csv")
        rows = list(csv.reader(io.StringIO(body)))
        self.assertEqual(len(rows), 1)
        # The same permit with a real end moment works: ended
        # 10:00 plus 45 entered minutes is watch until 10:45.
        self.post_ok(
            "/fire-watch",
            self.watch(permit_id="HW9-2982", watch_minutes="45"),
        )
        body = self.get_ok("/fire-watch")
        self.assertIn("Watching:</b> 1", body)
        self.assertIn("2027-04-15 10:45", body)
        fw = self.sql("SELECT id FROM fire_watches")[0][0]
        self.post_ok(
            f"/fire-watch/{fw}",
            {
                "form": "complete",
                "completed_at": "2027-04-15 10:45",
                "completed_by": "Mona2982",
            },
        )
        body = self.get_ok("/fire-watch.csv")
        self.assertIn("2027-04-15 10:45", body)
        self.assertIn("completed", body)
        self.assertEqual(
            self.sql("SELECT state FROM permits WHERE id=?", (hw,)), [("open",)]
        )


if __name__ == "__main__":
    unittest.main()
