"""Fire-watch correction resent with the recorded values.

Hand first, today 2027-01-11: HW-2620 work ends 10:00, entered
watch 45 minutes, so watch until 10:45. One check clear 10:15 by
Mona2620 (standing 1, clear 1), sign-off 10:50 by "Monaa2620" as
written. Resending the correction form with the standing watcher,
signer, work end and minutes changes nothing: it must be refused
by name and write no "no field changed" history line. The same
for the check correction resent with its standing moment, checker,
result and note. Real corrections still work: signer Monaa2620 ->
Mona2620, and the check note "" -> "area clear2620", each naming
old -> new once, counts standing.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchSameCorrectionWd2620Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co2620",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2620",
                "safety_manager_since": "2026-01-01",
                "hot_work_fire_watch_minutes": "45",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2620",
                "is_establishment": "1",
                "opened_date": "2026-01-01",
                "expected_duration": "one_year_or_longer",
                "log_arrangement": "own_log",
                "shared_log_with": "",
                "street_address": "1 Yard Rd",
                "city": "Springfield",
                "state": "IL",
                "zip": "62701",
                "naics_code": "236220",
                "industry_description": "Construction",
                "ein_number": "123456789",
                "size_code": "21",
                "establishment_type": "1",
            },
        )
        self.post_ok("/companies", {"name": "OWN2620", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Welder,Alpha Yard2620,"
            b"2025-01-01,employee\n"
        )
        status, _h, body = self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.assertTrue(status.startswith(("200", "303")), body[-400:])
        self.post_ok(
            "/permits",
            {
                "permit_id": "HW-2620",
                "type": "hot_work",
                "site": "Alpha Yard2620",
                "location": "Bay 2620",
                "company_id": "OWN2620",
                "issued_by": "Dan2620",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E1",
                "controls": "fire watch2620",
                "work_ended_at": "2027-01-11T10:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-2620",
                "watcher": "Mona2620",
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM fire_watches")[0][0])
        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "record_check",
                "checked_at": "2027-01-11 10:15",
                "checked_by": "Mona2620",
                "result": "clear",
                "note": "",
            },
        )
        self.check_pk = int(self.sql("SELECT MAX(id) FROM fire_watch_checks")[0][0])
        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-11 10:50",
                "completed_by": "Monaa2620",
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
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-500:]))
        return str(body)

    def get_ok(self, path: str) -> str:
        status, _h, body = self.c.request("GET", path)
        self.assertTrue(status.startswith("200"), (path, status, body[-500:]))
        return str(body)

    def correct_watch(self, signer: str) -> str:
        return self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "correct",
                "watcher": "Mona2620",
                "completed_by": signer,
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
                "reason": "signer spelled wrong2620",
                "actor": "Layla2620",
                "event_date": "2027-01-11",
            },
        )

    def correct_check(self, note: str) -> str:
        return self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "correct_check",
                "check_id": str(self.check_pk),
                "checked_at": "2027-01-11 10:15",
                "checked_by": "Mona2620",
                "result": "clear",
                "note": note,
                "reason": "note left off2620",
                "actor": "Layla2620",
                "event_date": "2027-01-11",
            },
        )

    def test_same_corrections_refused_real_ones_stand(self) -> None:
        page = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("completed", page)
        self.assertIn("2027-01-11 10:50 by Monaa2620", page)
        self.assertIn("standing checks: 1", page)
        self.assertIn("clear: 1", page)

        # Correction form resent with the standing values.
        refused = self.correct_watch("Monaa2620")
        self.assertIn("already stands", refused)
        self.assertEqual(
            self.sql("SELECT correction_note FROM fire_watches"),
            [("",)],
        )

        # A real correction still works, old -> new named once.
        self.correct_watch("Mona2620")
        page = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("2027-01-11 10:50 by Mona2620", page)
        self.assertIn("completed_by Monaa2620 -&gt; Mona2620", page)
        self.assertNotIn("no field changed", page)

        # Check correction resent with the standing values.
        refused = self.correct_check("")
        self.assertIn("already stands", refused)
        self.assertEqual(
            self.sql("SELECT correction_note FROM fire_watch_checks"),
            [("",)],
        )

        # A real check correction still works, counts stand.
        self.correct_check("area clear2620")
        page = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("standing checks: 1", page)
        self.assertIn("clear: 1", page)
        self.assertIn("area clear2620", page)
        self.assertNotIn("no field changed", page)
        self.assertEqual(
            self.sql(
                "SELECT watcher, completed_by, completed_at, "
                "work_ended_at, watch_minutes FROM fire_watches"
            ),
            [("Mona2620", "Mona2620", "2027-01-11 10:50", "2027-01-11 10:00", 45)],
        )


if __name__ == "__main__":
    unittest.main()
