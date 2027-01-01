"""QUEUE job 18: hot-work permit past end names its fire watch.

Hand first, today 2027-01-11:
- HW-2352 hot_work at Alpha Yard / Bay 2, window
  2027-01-08T08:00 to 2027-01-09T17:00, never closed:
  2027-01-11 minus 2027-01-09 = 2 days overdue. Fire watch
  Sara2352, work ended 2027-01-09 16:00, manager-entered
  60 minutes, so watch until 2027-01-09 17:00, unsigned.
  Today must name the permit, site, area, entered end, the
  2 days, and Sara2352 with the until moment, not signed off;
  reopening the app keeps it named.
- HW2-2352 ends 2027-01-12T17:00 with fire watch Omar2352
  (work ended 2027-01-11 09:00 + 60 = until 10:00): the
  permit is not past its end, so it is absent from the card.
- Signing Sara2352's watch off on 2027-01-11 keeps the permit
  named until an outcome, now read as signed off; closing the
  permit at 2027-01-11T09:05 with a reason clears only it.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class HotWorkMorningWd2352Tests(unittest.TestCase):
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
                "name": "Alpha Yard",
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
            b"employment_type\nE1,Worker One,Welder,Alpha Yard,"
            b"2025-01-01,employee\n"
        )
        self.c.post(
            "/import/roster",
            {"encoding": "utf-8"},
            files={"file": ("roster.csv", roster)},
        )
        self.permit(
            "HW-2352",
            "Bay 2",
            "2027-01-08T08:00",
            "2027-01-09T17:00",
            "2027-01-09T16:00",
        )
        self.permit(
            "HW2-2352",
            "Bay 4",
            "2027-01-11T08:00",
            "2027-01-12T17:00",
            "2027-01-11T09:00",
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW-2352",
                "watcher": "Sara2352",
                "work_ended_at": "2027-01-09 16:00",
                "watch_minutes": "60",
            },
        )
        self.post_ok(
            "/fire-watch",
            {
                "permit_id": "HW2-2352",
                "watcher": "Omar2352",
                "work_ended_at": "2027-01-11 09:00",
                "watch_minutes": "60",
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
                "site": "Alpha Yard",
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
        start = body.find("Expired-unclosed permits")
        self.assertNotEqual(start, -1, body[-2000:])
        return body[start : body.find("</div>", start)]

    def test_hot_work_past_end_names_fire_watch_until_closed(self) -> None:
        card = self.today_card()
        for text in (
            "HW-2352",
            "Alpha Yard",
            "Bay 2",
            "2027-01-09T17:00",
            "2 days overdue",
            "Sara2352",
            "2027-01-09 17:00",
            "not signed off",
        ):
            self.assertIn(text, card)
        self.assertNotIn("HW2-2352", card)
        self.assertNotIn("Omar2352", card)

        # Reopening the app on the same database keeps it named.
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.assertIn("Sara2352", self.today_card())

        conn = sqlite3.connect(self.db)
        watch_pk = conn.execute(
            "SELECT fw.id FROM fire_watches fw JOIN permits p "
            "ON p.id=fw.permit_pk WHERE p.permit_id='HW-2352'"
        ).fetchone()[0]
        permit_pk = conn.execute(
            "SELECT id FROM permits WHERE permit_id='HW-2352'"
        ).fetchone()[0]
        conn.close()
        self.post_ok(
            f"/fire-watch/{watch_pk}",
            {
                "form": "complete",
                "completed_at": "2027-01-11 09:00",
                "completed_by": "Sara2352",
            },
        )
        card = self.today_card()
        self.assertIn("HW-2352", card)
        self.assertIn("signed off", card)
        self.assertNotIn("not signed off", card)

        self.post_ok(
            f"/permits/{permit_pk}/close",
            {
                "closed_at": "2027-01-11T09:05",
                "reason": "area checked, watch signed off",
            },
        )
        self.assertNotIn("HW-2352", self.today_card())


if __name__ == "__main__":
    unittest.main()
