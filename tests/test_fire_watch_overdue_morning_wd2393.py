"""Fire watch past its until moment, permit not yet expired.

Hand first, today 2027-01-11: HW-2393 permit runs to
2027-01-12T17:00, work ended 2027-01-10 16:00, entered 60
minutes, watch until 2027-01-10 17:00, Sara2393 not signed
off = 1 day past until date, latest check smoke_or_fire
16:45. Today must name it though the permit is not expired.
HW2-2393 until today 10:00 unsigned: absent. HW3-2393 signed
off: absent. Reopen keeps it; clear check 2027-01-11 08:00
and sign-off 08:05 clear only HW-2393.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchOverdueWd2393Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla Mansour",
                "safety_manager_since": "2026-01-01",
                "hot_work_fire_watch_minutes": "60",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha Yard2393",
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
        self.post_ok("/companies", {"name": "OWN", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One,Welder,Alpha Yard2393,"
            b"2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.permit(
            "HW-2393",
            "Bay 2",
            "2027-01-10T08:00",
            "2027-01-12T17:00",
            "2027-01-10T16:00",
        )
        self.permit(
            "HW2-2393",
            "Bay 4",
            "2027-01-11T08:00",
            "2027-01-12T17:00",
            "2027-01-11T09:00",
        )
        self.permit(
            "HW3-2393",
            "Bay 6",
            "2027-01-10T08:00",
            "2027-01-12T17:00",
            "2027-01-10T16:00",
        )
        for pid, watcher, ended in (
            ("HW-2393", "Sara2393", "2027-01-10 16:00"),
            ("HW2-2393", "Omar2393", "2027-01-11 09:00"),
            ("HW3-2393", "Lina2393", "2027-01-10 16:00"),
        ):
            self.post_ok(
                "/fire-watch",
                {
                    "permit_id": pid,
                    "watcher": watcher,
                    "work_ended_at": ended,
                    "watch_minutes": "60",
                },
            )
        conn = sqlite3.connect(self.db)
        self.watch_pk = conn.execute(
            "SELECT fw.id FROM fire_watches fw JOIN permits p "
            "ON p.id=fw.permit_pk WHERE p.permit_id='HW-2393'"
        ).fetchone()[0]
        hw3 = conn.execute(
            "SELECT fw.id FROM fire_watches fw JOIN permits p "
            "ON p.id=fw.permit_pk WHERE p.permit_id='HW3-2393'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/fire-watch/{self.watch_pk}",
            {
                "form": "record_check",
                "checked_at": "2027-01-10 16:45",
                "checked_by": "Sara2393",
                "result": "smoke_or_fire",
                "note": "smoke in lagging2393",
            },
        )
        self.post_ok(
            f"/fire-watch/{hw3}",
            {
                "form": "complete",
                "completed_at": "2027-01-10 17:05",
                "completed_by": "Lina2393",
            },
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def permit(
        self,
        permit_id: str,
        location: str,
        starts_at: str,
        ends_at: str,
        work_ended_at: str,
    ) -> None:
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": "Alpha Yard2393",
                "location": location,
                "company_id": "OWN",
                "issued_by": "Dan",
                "starts_at": starts_at,
                "ends_at": ends_at,
                "workers": "E1",
                "controls": "fire watch",
                "work_ended_at": work_ended_at,
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

    def today_card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        start = body.find("Fire watches past watch-until")
        self.assertNotEqual(start, -1, body[-2000:])
        return body[start : body.find("</div>", start)]

    def test_unsigned_watch_past_until_named_until_signed_off(self) -> None:
        card = self.today_card()
        for text in (
            "HW-2393",
            "Alpha Yard2393",
            "Bay 2",
            "Sara2393",
            "2027-01-10 17:00",
            "1 day past watch-until",
            "not signed off",
            "smoke or fire",
            "2027-01-10 16:45",
        ):
            self.assertIn(text, card)
        self.assertNotIn("HW2-2393", card)
        self.assertNotIn("Omar2393", card)
        self.assertNotIn("HW3-2393", card)
        self.assertNotIn("Lina2393", card)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Sara2393", self.today_card())
        self.post_ok(
            f"/fire-watch/{self.watch_pk}",
            {
                "form": "record_check",
                "checked_at": "2027-01-11 08:00",
                "checked_by": "Sara2393",
                "result": "clear",
                "note": "area rechecked2393",
            },
        )
        self.post_ok(
            f"/fire-watch/{self.watch_pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-11 08:05",
                "completed_by": "Sara2393",
            },
        )
        self.assertNotIn("HW-2393", self.today_card())


if __name__ == "__main__":
    unittest.main()
