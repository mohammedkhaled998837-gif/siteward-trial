"""Completed fire-watch signer typo corrected from the screen.

Hand first, today 2027-01-11: HW-2466 work ends 10:00, entered
watch 45 minutes, so watch until 10:45. Mona2466 signs off at
10:50 but completed_by is written "Monaa2466". Correcting only
that spelling with a reason keeps completed status, 10:50,
10:00, 45 minutes and 10:45; old -> new and the reason stay
named, and CSV carries Mona2466. Blank signer, no reason, or
changing minutes after sign-off is refused with nothing stored.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date
from typing import Any

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchSignerTypoWd2466Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co2466",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla2466",
                "safety_manager_since": "2026-01-01",
                "hot_work_fire_watch_minutes": "45",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2466",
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
        self.post_ok("/companies", {"name": "OWN2466", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Welder,Alpha Yard2466,"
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
                "permit_id": "HW-2466",
                "type": "hot_work",
                "site": "Alpha Yard2466",
                "location": "Bay 2466",
                "company_id": "OWN2466",
                "issued_by": "Dan2466",
                "starts_at": "2027-01-11T08:00",
                "ends_at": "2027-01-11T16:00",
                "workers": "E1",
                "controls": "fire watch2466",
                "work_ended_at": "2027-01-11T10:00",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-2466",
                "watcher": "Mona2466",
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": "45",
            },
        )
        self.pk = int(self.sql("SELECT MAX(id) FROM fire_watches")[0][0])
        self.post_ok(
            f"/fire-watch/{self.pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-11 10:50",
                "completed_by": "Monaa2466",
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

    def correct(self, signer: str, minutes: str, reason: str) -> tuple[str, str]:
        status, _h, body = self.c.post(
            f"/fire-watch/{self.pk}",
            {
                "form": "correct",
                "watcher": "Mona2466",
                "completed_by": signer,
                "work_ended_at": "2027-01-11 10:00",
                "watch_minutes": minutes,
                "reason": reason,
                "actor": "Layla2466",
                "event_date": "2027-01-11",
            },
        )
        return str(status), str(body)

    def test_signer_typo_corrected_completed_watch_stands(self) -> None:
        page = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("completed", page)
        self.assertIn("2027-01-11 10:50 by Monaa2466", page)
        self.assertIn("2027-01-11 10:45", page)

        _status, body = self.correct("Mona2466", "45", "")
        self.assertIn("reason", body.lower())
        _status, body = self.correct("", "45", "signer spelled wrong2466")
        self.assertIn("completed_by", body)
        _status, body = self.correct("Mona2466", "90", "signer spelled wrong2466")
        self.assertIn("signed off", body)
        self.assertEqual(
            self.sql(
                "SELECT watcher, completed_by, completed_at, "
                "work_ended_at, watch_minutes FROM fire_watches"
            ),
            [("Mona2466", "Monaa2466", "2027-01-11 10:50", "2027-01-11 10:00", 45)],
        )

        status, _body = self.correct("Mona2466", "45", "signer spelled wrong2466")
        self.assertTrue(status.startswith("303"), status)
        page = self.get_ok(f"/fire-watch/{self.pk}")
        self.assertIn("completed", page)
        self.assertIn("2027-01-11 10:50 by Mona2466", page)
        self.assertIn("Monaa2466", page)
        self.assertIn("signer spelled wrong2466", page)
        self.assertIn("2027-01-11 10:45", page)
        csv_body = self.get_ok("/fire-watch.csv")
        self.assertIn("Mona2466", csv_body)
        # wd2556: the CSV correction_note now names the old spelling
        # with its reason, like the watch page; numbers unchanged.
        self.assertIn("completed_by Monaa2466 -> Mona2466", csv_body)
        self.assertEqual(
            self.sql(
                "SELECT watcher, completed_by, completed_at, "
                "work_ended_at, watch_minutes FROM fire_watches"
            ),
            [("Mona2466", "Mona2466", "2027-01-11 10:50", "2027-01-11 10:00", 45)],
        )


if __name__ == "__main__":
    unittest.main()
