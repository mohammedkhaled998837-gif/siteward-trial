"""Fire watch with smoke found, still inside its watch period.

Hand first, today 2027-01-11, site Alpha1210S20 opened
2026-12-01, hot-work permits to 2027-01-13T17:00:
- HW-A1210S20 Bay A, work ended 2027-01-10 16:00, entered watch
  2880 minutes = 48 hours, until 2027-01-12 16:00 (after today).
  Latest check 2027-01-10 16:45 by Sara1210S20 smoke_or_fire,
  unsigned: named on Today, because sign-off is refused until a
  later clear check stands.
- HW-B1210S20 Bay B, same window, latest check clear: absent.
- HW-C1210S20 Bay C, smoke 2027-01-10 16:45 then clear
  2027-01-11 08:00: absent, the latest check stands clear.
- HW-D1210S20 Bay D, 60 minutes, until 2027-01-10 17:00, one day
  past, smoke 16:45: named in the past-watch-until card only,
  never duplicated in the smoke card.
- A clear check on HW-A1210S20 at 2027-01-11 09:00 clears only
  HW-A1210S20; HW-D1210S20 stays past watch-until.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FireWatchSmokeToday1210S20Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/settings",
            {
                "rule_set": "US-OSHA-1904",
                "company_name": "Morning Co1210S20",
                "import_date_format": "DMY",
                "hours_grain": "site",
                "safety_manager_name": "Layla1210S20",
                "safety_manager_since": "2026-01-01",
                "hot_work_fire_watch_minutes": "60",
            },
        )
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S20",
                "is_establishment": "1",
                "opened_date": "2026-12-01",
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
        self.post_ok("/companies", {"name": "OWN1210S20", "kind": "subcontractor"})
        roster = (
            b"employee_id,full_name,job_title,site,hire_date,"
            b"employment_type\nE1,Worker One1210S20,Welder,Alpha1210S20,"
            b"2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        for permit_id, bay in (
            ("HW-A1210S20", "Bay A"),
            ("HW-B1210S20", "Bay B"),
            ("HW-C1210S20", "Bay C"),
            ("HW-D1210S20", "Bay D"),
        ):
            self.permit(permit_id, bay)
        for permit_id, watcher, minutes in (
            ("HW-A1210S20", "Sara1210S20", "2880"),
            ("HW-B1210S20", "Omar1210S20", "2880"),
            ("HW-C1210S20", "Mona1210S20", "2880"),
            ("HW-D1210S20", "Lina1210S20", "60"),
        ):
            self.post_ok(
                "/fire-watch",
                {
                    "permit_id": permit_id,
                    "watcher": watcher,
                    "work_ended_at": "2027-01-10 16:00",
                    "watch_minutes": minutes,
                },
            )
        self.check(
            "HW-A1210S20",
            "2027-01-10 16:45",
            "Sara1210S20",
            "smoke_or_fire",
            "smoke in lagging1210S20",
        )
        self.check("HW-B1210S20", "2027-01-10 16:45", "Omar1210S20", "clear", "")
        self.check(
            "HW-C1210S20",
            "2027-01-10 16:45",
            "Mona1210S20",
            "smoke_or_fire",
            "smoke at column1210S20",
        )
        self.check("HW-C1210S20", "2027-01-11 08:00", "Mona1210S20", "clear", "")
        self.check(
            "HW-D1210S20",
            "2027-01-10 16:45",
            "Lina1210S20",
            "smoke_or_fire",
            "smoke in duct1210S20",
        )

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> str:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-600:]))
        return str(body)

    def permit(self, permit_id: str, location: str) -> None:
        status, _h, body = self.c.post(
            "/permits",
            {
                "permit_id": permit_id,
                "type": "hot_work",
                "site": "Alpha1210S20",
                "location": location,
                "company_id": "OWN1210S20",
                "issued_by": "Dan1210S20",
                "starts_at": "2027-01-10T08:00",
                "ends_at": "2027-01-13T17:00",
                "workers": "E1",
                "controls": "fire watch",
                "work_ended_at": "2027-01-10T16:00",
            },
        )
        self.assertTrue(status.startswith("303"), (status, body[-600:]))

    def watch_pk(self, permit_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT fw.id FROM fire_watches fw JOIN permits p "
            "ON p.id=fw.permit_pk WHERE p.permit_id=?",
            (permit_id,),
        ).fetchone()
        conn.close()
        return int(row[0])

    def check(self, permit_id: str, at: str, by: str, result: str, note: str) -> None:
        self.post_ok(
            f"/fire-watch/{self.watch_pk(permit_id)}",
            {
                "form": "record_check",
                "checked_at": at,
                "checked_by": by,
                "result": result,
                "note": note,
            },
        )

    def today_card(self, title: str) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-600:]))
        start = body.find(title)
        self.assertNotEqual(start, -1, body[-2000:])
        return body[start : body.find("</div>", start)]

    def test_smoke_found_watch_named_on_today_until_clear_check(self) -> None:
        card = self.today_card("Fire watches with smoke or fire found")
        for text in (
            "HW-A1210S20",
            "Alpha1210S20",
            "Bay A",
            "Sara1210S20",
            "smoke or fire",
            "2027-01-10 16:45",
            "2027-01-12 16:00",
            "not signed off",
        ):
            self.assertIn(text, card)
        for text in ("HW-B1210S20", "HW-C1210S20", "HW-D1210S20"):
            self.assertNotIn(text, card)
        past = self.today_card("Fire watches past watch-until")
        self.assertIn("HW-D1210S20", past)
        self.assertIn("1 day past watch-until", past)
        self.assertNotIn("HW-A1210S20", past)
        self.check("HW-A1210S20", "2027-01-11 09:00", "Sara1210S20", "clear", "")
        card = self.today_card("Fire watches with smoke or fire found")
        self.assertNotIn("HW-A1210S20", card)
        past = self.today_card("Fire watches past watch-until")
        self.assertIn("HW-D1210S20", past)


if __name__ == "__main__":
    unittest.main()
