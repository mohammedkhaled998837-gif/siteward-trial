"""Never-checked first-aid kit stays named on Today from placement.

Hand first, today 2027-01-11, site opened 2026-12-01:
- FA-1210S30 placed 2027-01-06, interval 7, no check: due
  2027-01-13, yet named on Today as never checked, placed
  2027-01-06.
- FA2-1210S30 placed 2027-01-11, interval 7, no check: named
  from its placed day.
- FA3-1210S30 placed 2027-01-06, complete check 2027-01-10:
  due 2027-01-17, absent from the card.
- FA4-1210S30 placed 2027-01-06, complete check 2027-01-08
  then withdrawn: no standing check, named again.
- FA5-1210S30 placed 2027-01-12 (after today): not named yet.
- Complete check FA-1210S30 on 2027-01-11: it leaves the card;
  FA2/FA4 remain.
"""

import os
import sqlite3
import tempfile
import unittest
from datetime import date

from siteward.web import SitewardApp
from tests.test_import_form_bugs import Client


class FirstAidNeverCheckedTodayWatchdog1210s30Tests(unittest.TestCase):
    def setUp(self) -> None:
        fd, self.db = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.c = Client(SitewardApp(self.db, today_fn=lambda: date(2027, 1, 11)))
        self.post_ok(
            "/sites",
            {
                "name": "Alpha1210S30",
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

    def tearDown(self) -> None:
        os.unlink(self.db)

    def post_ok(self, path: str, fields: dict[str, str]) -> None:
        status, _h, body = self.c.post(path, fields)
        self.assertTrue(status.startswith(("200", "303")), (path, status, body[-400:]))

    def pk(self, kit_id: str) -> int:
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT id FROM first_aid_kits WHERE kit_id=?", (kit_id,)
        ).fetchone()
        conn.close()
        return int(row[0])

    def kit(self, kit_id: str, placed: str, location: str) -> None:
        self.post_ok(
            "/first-aid",
            {
                "kit_id": kit_id,
                "site_id": "1",
                "location": location,
                "contents": "bandages; gauze; gloves",
                "responsible": "Ana1210S30",
                "placed_date": placed,
                "check_interval_days": "7",
                "notes": "",
            },
        )

    def check(self, kit_id: str, checked: str) -> int:
        self.post_ok(
            f"/first-aid/{self.pk(kit_id)}",
            {
                "form": "check",
                "checked_date": checked,
                "checked_by": "Checker1210S30",
                "result": "complete",
                "missing_items": "",
                "notes": "",
            },
        )
        conn = sqlite3.connect(self.db)
        row = conn.execute(
            "SELECT MAX(id) FROM first_aid_checks WHERE kit_pk=?",
            (self.pk(kit_id),),
        ).fetchone()
        conn.close()
        return int(row[0])

    def today_card(self) -> str:
        status, _h, body = self.c.request("GET", "/")
        self.assertTrue(status.startswith("200"), (status, body[-400:]))
        start = body.find("First-aid kits needing attention")
        self.assertNotEqual(start, -1, body[-2000:])
        return body[start : body.find("</div>", start)]

    def test_never_checked_named_until_first_standing_check(self) -> None:
        self.kit("FA-1210S30", "2027-01-06", "Gate cabin")
        self.kit("FA2-1210S30", "2027-01-11", "North cabin")
        self.kit("FA3-1210S30", "2027-01-06", "East cabin")
        self.kit("FA4-1210S30", "2027-01-06", "West cabin")
        self.kit("FA5-1210S30", "2027-01-12", "Roof cabin")
        self.check("FA3-1210S30", "2027-01-10")
        gone = self.check("FA4-1210S30", "2027-01-08")
        self.post_ok(
            f"/first-aid/{self.pk('FA4-1210S30')}",
            {
                "form": "withdraw_check",
                "check_id": str(gone),
                "reason": "checked the wrong kit1210S30",
                "actor": "Ana1210S30",
                "event_date": "2027-01-11",
            },
        )
        card = self.today_card()
        self.assertIn("FA-1210S30", card)
        self.assertIn("never checked, placed 2027-01-06", card)
        self.assertIn("FA2-1210S30", card)
        self.assertIn("FA4-1210S30", card)
        self.assertNotIn("FA3-1210S30", card)
        self.assertNotIn("FA5-1210S30", card)
        self.check("FA-1210S30", "2027-01-11")
        card = self.today_card()
        self.assertNotIn("FA-1210S30", card)
        self.assertIn("FA2-1210S30", card)
        self.assertIn("FA4-1210S30", card)


if __name__ == "__main__":
    unittest.main()
